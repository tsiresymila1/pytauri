//! The native side of every iOS app made without Rust: CPython embedded in the Tauri app,
//! Python owns the Tauri event loop, `pytauri_wheel.ext_mod` linked in.
//!
//! The same library is in all the apps: what differs is in `pytauri.json`, at the top of
//! the Python root, the directory `python` of the app. Its counterpart in Swift is in
//! `swift/`, compiled with the app.

mod native;

use std::{
    ffi::CString,
    fs,
    panic::catch_unwind,
    path::{Path, PathBuf},
    time::Instant,
};

use pyo3::wrap_pymodule;
use pytauri::standalone::{PythonInterpreterBuilder, PythonInterpreterEnv, PythonScript};

/// `pytauri.json`, written by `pytauri-next ios`.
#[derive(serde::Deserialize)]
struct AppConfig {
    /// `module:function` of the app (`[tool.pytauri-next] app`).
    main: String,
    /// A debug build: `pytauri-next ios dev` may replace the app's code.
    debug: bool,
}

/// The extension module of `pytauri_wheel`, with the native plugins of the app.
#[pyo3::pymodule(gil_used = false)]
#[pyo3(name = "ios_ext_mod")] // not `ext_mod`: that symbol is in `pytauri_wheel_lib`
pub mod ext_mod {
    use pyo3::prelude::*;

    #[pymodule_init]
    fn init(module: &Bound<'_, PyModule>) -> PyResult<()> {
        pytauri::pymodule_export(module, pytauri_wheel_lib::context_factory, |_, _| {
            Ok(tauri::Builder::default())
        })?;
        module.add_function(wrap_pyfunction!(crate::native::ios_call, module)?)?;
        module.add_function(wrap_pyfunction!(crate::native::ios_listen, module)?)?;
        module.add_function(wrap_pyfunction!(crate::native::ios_close, module)?)
    }
}

/// Private files of the app, that `ios dev` writes from the computer.
fn work_dir() -> Result<PathBuf, String> {
    let home = std::env::var_os("HOME").ok_or("no HOME")?;
    let dir = Path::new(&home).join("Library/pytauri");
    fs::create_dir_all(&dir).map_err(|e| format!("{}: {e}", dir.display()))?;
    Ok(dir)
}

/// The Python code run as `__main__` (see `main.py`), for this app and build.
fn main_code(work: &Path, config: &AppConfig) -> String {
    let app = config.main.as_str();
    let (module, function) = app.split_once(':').unwrap_or((app, "main"));
    include_str!("main.py")
        .replace("@DEBUG@", if config.debug { "True" } else { "False" })
        .replace("@WORK@", &work.display().to_string())
        .replace("@MODULE@", module)
        .replace("@FUNCTION@", function)
}

/// The exit code of Python. It does not return while the app runs.
fn try_start(work: &Path) -> Result<i32, String> {
    let start = Instant::now();
    let exe = std::env::current_exe().map_err(|e| format!("no executable: {e}"))?;
    let root = exe.parent().unwrap_or(Path::new("/")).join("python");
    let json = root.join("pytauri.json");
    let config: AppConfig = fs::read(&json)
        .map_err(|e| e.to_string())
        .and_then(|data| serde_json::from_slice(&data).map_err(|e| e.to_string()))
        .map_err(|e| format!("{}: {e}", json.display()))?;
    let code = main_code(work, &config);
    // the app is signed: nothing can be written in it
    std::env::set_var("PYTHONDONTWRITEBYTECODE", "1");
    let env = PythonInterpreterEnv::Standalone(root.into());
    let script = PythonScript::Code(code.into());
    let interpreter = PythonInterpreterBuilder::new(env, script, |py| wrap_pymodule!(ext_mod)(py))
        .build()
        .map_err(|e| format!("python init failed: {e}"))?;
    if config.debug {
        println!("[pytauri] Python started in {:?}", start.elapsed());
    }
    Ok(interpreter.run())
}

/// Run the app: called by `main.swift`, on the main thread. Returns if Python cannot start
/// or fails before the window opens, with what to tell the user (freed by nobody: the app
/// only shows it).
#[no_mangle]
extern "C" fn pytauri_start() -> *const std::ffi::c_char {
    let failure = catch_unwind(|| {
        let work = match work_dir() {
            Ok(work) => work,
            Err(err) => return err,
        };
        let trace = work.join("crash.txt");
        let _ = fs::remove_file(&trace);
        match try_start(&work) {
            Ok(code) => fs::read_to_string(&trace)
                .unwrap_or_else(|_| format!("Python exited with the code {code}")),
            Err(err) => err,
        }
    })
    .unwrap_or_else(|_| "the native side panicked: see the logs".into());
    // one line, for `pytauri-next ios`; Python has written its traceback
    eprintln!("[pytauri] failed: {}", failure.lines().next().unwrap_or_default());
    CString::new(failure.replace('\0', " "))
        .unwrap_or_default()
        .into_raw()
}
