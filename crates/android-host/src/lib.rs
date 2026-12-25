//! The native side of every Android app made without Rust: CPython embedded in the Tauri
//! app, Python owns the Tauri event loop, `pytauri_wheel.ext_mod` linked in.
//!
//! The same library is in all the apps: what differs is in `pytauri.json`, at the top of
//! the Python root. Its Java classes are in the package `pytauri.host`, whatever the
//! application id is.

mod native;
mod python_root;

use std::{
    collections::HashMap,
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
    /// The Kotlin plugins of the app: name -> class.
    plugins: HashMap<String, String>,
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
        module.add_function(wrap_pyfunction!(crate::native::android_call, module)?)?;
        module.add_function(wrap_pyfunction!(crate::native::android_listen, module)?)?;
        module.add_function(wrap_pyfunction!(crate::native::android_close, module)?)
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

/// What Python runs in this process.
#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Mode {
    /// The app and its window.
    App,
    /// `pytauri_wheel.background`: the services and the periodic tasks, without a window.
    Background,
}

/// The Python code run as `__main__` (see `main.py`), for this app and build.
fn main_code(files: &Path, config: &AppConfig, mode: Mode) -> String {
    let app = config.main.as_str();
    let (module, function) = app.split_once(':').unwrap_or((app, "main"));
    let python = |value| if value { "True" } else { "False" };
    include_str!("main.py")
        .replace("@DEBUG@", python(config.debug))
        .replace("@BACKGROUND@", python(mode == Mode::Background))
        .replace("@HOME@", &files.display().to_string())
        .replace("@MODULE@", module)
        .replace("@FUNCTION@", function)
}

#[tauri::mobile_entry_point]
fn run() {
    start(Mode::App);
}

/// Run Python in this process until its end; once per process.
pub(crate) fn start(mode: Mode) {
    let failure = match try_start(mode) {
        Ok(0) => return,
        Ok(code) => {
            let trace = app_files_dir().map(|dir| dir.join("crash.txt"));
            let text = trace.and_then(|path| {
                let text = fs::read_to_string(&path)?;
                fs::remove_file(path)?;
                Ok(text)
            });
            text.unwrap_or_else(|_| format!("Python exited with the code {code}"))
        }
        Err(err) => {
            log(ERROR, &err);
            err
        }
    };
    if mode == Mode::App {
        if let Err(err) = native::show_failure(&failure) {
            log(ERROR, &err);
        }
    }
}

/// The exit code of Python.
fn try_start(mode: Mode) -> Result<i32, String> {
    let start = Instant::now();
    let files = app_files_dir().map_err(|e| format!("no files dir: {e}"))?;
    let root = files.join("python");
    if python_root::ensure(&root).map_err(|e| format!("extracting the Python root failed: {e}"))? {
        log(INFO, &format!("Python root extracted in {:?}", start.elapsed()));
    }
    let config = read_config(&root).map_err(|e| format!("reading pytauri.json failed: {e}"))?;
    let code = main_code(&files, &config, mode);
    native::set_plugins(config.plugins);

    let start = Instant::now();
    let env = PythonInterpreterEnv::Standalone(root.into());
    let script = PythonScript::Code(code.into());
    let interpreter = PythonInterpreterBuilder::new(env, script, |py| wrap_pymodule!(ext_mod)(py))
        .build()
        .map_err(|e| format!("python init failed: {e}"))?;
    log(INFO, &format!("Python started in {:?}", start.elapsed()));
    let code = interpreter.run();
    log(INFO, &format!("python exited with {code}"));
    Ok(code)
}
