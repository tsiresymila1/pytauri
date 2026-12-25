//! The native side of every Android app made without Rust: CPython embedded in the Tauri
//! app, Python owns the Tauri event loop, `pytauri_wheel.ext_mod` linked in.
//!
//! The same library is in all the apps: what differs is in `pytauri.json`, at the top of
//! the Python root. Its Java classes are in the package `pytauri.host`, whatever the
//! application id is.

mod native;
mod python_root;

use std::{
    fs, io,
    path::{Path, PathBuf},
    time::Instant,
};

use pyo3::wrap_pymodule;
use pytauri::standalone::{PythonInterpreterBuilder, PythonInterpreterEnv, PythonScript};

/// `pytauri.json`, written by `pytauri-next android`.
#[derive(serde::Deserialize)]
pub(crate) struct AppConfig {
    /// `module:function` of the app (`[tool.pytauri-next] app`).
    main: String,
    /// A debug build: `pytauri-next android dev` may replace the app's code.
    debug: bool,
    /// The Kotlin plugins of the app: name, Kotlin package, class.
    plugins: Vec<(String, String, String)>,
}

fn read_config(root: &Path) -> Result<AppConfig, Box<dyn std::error::Error>> {
    Ok(serde_json::from_slice(&fs::read(root.join("pytauri.json"))?)?)
}

const INFO: i32 = 4;
const ERROR: i32 = 6;

fn log(prio: i32, msg: &str) {
    extern "C" {
        fn __android_log_write(prio: i32, tag: *const u8, text: *const u8) -> i32;
    }
    let text = format!("{}\0", msg.replace('\0', " "));
    // SAFETY: both strings are NUL-terminated and outlive the call
    unsafe { __android_log_write(prio, b"pytauri\0".as_ptr(), text.as_ptr()) };
}

/// The extension module of `pytauri_wheel`, with the native plugins of the app.
#[pyo3::pymodule(gil_used = false)]
#[pyo3(name = "android_ext_mod")] // not `ext_mod`: that symbol is in `pytauri_wheel_lib`
pub mod ext_mod {
    use pyo3::prelude::*;

    #[pymodule_init]
    fn init(module: &Bound<'_, PyModule>) -> PyResult<()> {
        pytauri::pymodule_export(module, pytauri_wheel_lib::context_factory, |_, _| {
            Ok(crate::native::register(tauri::Builder::default()))
        })?;
        module.add_function(wrap_pyfunction!(crate::native::android_call, module)?)
    }
}

/// `/data/data/<pkg>/files`. Android sets the process name to the package name,
/// so `/proc/self/cmdline` gives it without JNI.
// ponytail: primary user only; /data/user/<n> for other users, ceiling is multi-user devices.
fn app_files_dir() -> io::Result<PathBuf> {
    let cmdline = fs::read("/proc/self/cmdline")?;
    let pkg = cmdline.split(|b| *b == 0).next().unwrap_or_default();
    let pkg = String::from_utf8_lossy(pkg);
    let pkg = pkg.split(':').next().unwrap_or_default(); // `pkg:service` processes
    Ok(PathBuf::from(format!("/data/data/{pkg}/files")))
}

/// The Python code run as `__main__` (see `main.py`), for this app and build.
fn main_code(files: &Path, config: &AppConfig) -> String {
    let app = config.main.as_str();
    let (module, function) = app.split_once(':').unwrap_or((app, "main"));
    include_str!("main.py")
        .replace(
            "@DEBUG@",
            if config.debug {
                "True"
            } else {
                "False"
            },
        )
        .replace("@HOME@", &files.display().to_string())
        .replace("@MODULE@", module)
        .replace("@FUNCTION@", function)
}

#[tauri::mobile_entry_point]
fn run() {
    let start = Instant::now();
    let files = match app_files_dir() {
        Ok(dir) => dir,
        Err(err) => return log(ERROR, &format!("no files dir: {err}")),
    };
    let root = files.join("python");
    match python_root::ensure(&root) {
        Ok(true) => log(
            INFO,
            &format!("Python root extracted in {:?}", start.elapsed()),
        ),
        Ok(false) => {}
        Err(err) => return log(ERROR, &format!("extracting the Python root failed: {err}")),
    }

    let config = match read_config(&root) {
        Ok(config) => config,
        Err(err) => return log(ERROR, &format!("reading pytauri.json failed: {err}")),
    };
    let code = main_code(&files, &config);
    native::set_plugins(config.plugins);

    let start = Instant::now();
    let env = PythonInterpreterEnv::Standalone(root.into());
    let script = PythonScript::Code(code.into());
    let builder = PythonInterpreterBuilder::new(env, script, |py| wrap_pymodule!(ext_mod)(py));
    match builder.build() {
        Ok(interpreter) => {
            log(INFO, &format!("Python started in {:?}", start.elapsed()));
            let code = interpreter.run();
            log(INFO, &format!("python exited with {code}"));
        }
        Err(err) => log(ERROR, &format!("python init failed: {err}")),
    }
}
