// Spike: CPython embedded in a Tauri Android app, Python owns the Tauri event loop.
//
// The Python root (stdlib + site-packages) is packed into the APK as assets
// under `assets/python/` (see `scripts/stage-python-assets.sh`). On first launch
// it is extracted to the app files dir, then the interpreter starts on it.

use std::{
    fs::{self, File},
    io,
    path::{Component, Path, PathBuf},
};

use pytauri::standalone::{PythonInterpreterBuilder, PythonInterpreterEnv, PythonScript};
use pyo3::wrap_pymodule;

/// Marks a completed extraction; a new app version re-extracts.
const EXTRACT_VERSION: &str = env!("CARGO_PKG_VERSION");
/// Entries under this prefix in the APK are the Python root.
const APK_PYTHON_PREFIX: &str = "assets/python/";

// In-memory `ext_mod`, same wiring as `examples/tauri-app`: exports `pytauri` to Python.
#[pyo3::pymodule(gil_used = false)]
#[pyo3(name = "ext_mod")]
pub mod ext_mod {
    use pyo3::prelude::*;

    #[pymodule_init]
    fn init(module: &Bound<'_, PyModule>) -> PyResult<()> {
        pytauri::pymodule_export(
            module,
            |_args, _kwargs| Ok(tauri::generate_context!()),
            |_args, _kwargs| Ok(tauri::Builder::default()),
        )
    }
}

/// `/data/data/<pkg>/files`. Android sets the process name to the package name,
/// so `/proc/self/cmdline` gives it without JNI.
// ponytail: primary user only; /data/user/<n> for other users, ceiling is multi-user devices.
fn app_files_dir() -> io::Result<PathBuf> {
    let cmdline = fs::read("/proc/self/cmdline")?;
    let pkg = cmdline.split(|b| *b == 0).next().unwrap_or_default();
    let pkg = String::from_utf8_lossy(pkg);
    Ok(PathBuf::from(format!("/data/data/{pkg}/files")))
}

/// The APK this process runs from, found among the mappings in `/proc/self/maps`.
fn apk_path() -> io::Result<PathBuf> {
    let maps = fs::read_to_string("/proc/self/maps")?;
    maps.lines()
        .filter_map(|line| line.split_whitespace().last())
        .find_map(|path| path.find(".apk").map(|i| PathBuf::from(&path[..i + 4])))
        .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "no .apk in /proc/self/maps"))
}

/// Extracts the APK's `assets/python/` tree to `root`, unless already done for this version.
fn ensure_python_root(root: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let marker = root.join(".extracted");
    if fs::read_to_string(&marker).ok().as_deref() == Some(EXTRACT_VERSION) {
        return Ok(());
    }

    let apk = apk_path()?;
    let mut archive = zip::ZipArchive::new(File::open(&apk)?)?;
    fs::create_dir_all(root)?;
    for i in 0..archive.len() {
        let mut entry = archive.by_index(i)?;
        let Some(rel) = entry.name().strip_prefix(APK_PYTHON_PREFIX) else {
            continue;
        };
        // Only plain components: no `..`, no absolute paths, so an entry cannot escape `root`.
        let rel = PathBuf::from(rel);
        if !rel.components().all(|c| matches!(c, Component::Normal(_))) {
            return Err(format!("unsafe path in APK: {}", rel.display()).into());
        }
        let dest = root.join(rel);
        if entry.is_dir() {
            fs::create_dir_all(&dest)?;
        } else {
            if let Some(parent) = dest.parent() {
                fs::create_dir_all(parent)?;
            }
            io::copy(&mut entry, &mut File::create(&dest)?)?;
        }
    }
    fs::write(&marker, EXTRACT_VERSION)?;
    Ok(())
}

#[tauri::mobile_entry_point]
fn run() {
    let root = match app_files_dir() {
        Ok(dir) => dir.join("python"),
        Err(err) => return eprintln!("PYTAURI_SPIKE no files dir: {err}"),
    };
    if let Err(err) = ensure_python_root(&root) {
        return eprintln!("PYTAURI_SPIKE extract failed: {err}");
    }

    let py_env = PythonInterpreterEnv::Standalone(root.into());
    let builder = PythonInterpreterBuilder::new(py_env, PythonScript::Module("android_spike".into()), |py| {
        wrap_pymodule!(ext_mod)(py)
    });
    match builder.build() {
        Ok(interpreter) => {
            let code = interpreter.run();
            eprintln!("PYTAURI_SPIKE python exited with {code}");
        }
        Err(err) => eprintln!("PYTAURI_SPIKE python init failed: {err}"),
    }
    // Python owns the Tauri event loop (see android_spike/app.py).
}
