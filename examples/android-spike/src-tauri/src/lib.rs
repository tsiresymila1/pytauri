// Spike: CPython embedded in a Tauri Android app.
//
// Python runs first, in-process, then the Tauri app starts. Python is
// standalone: its stdlib lives in the app files dir (see scripts in the spike notes).

use pytauri::standalone::{PythonInterpreterBuilder, PythonInterpreterEnv, PythonScript};
use pyo3::wrap_pymodule;

#[pyo3::pymodule]
#[pyo3(name = "ext_mod")]
pub mod ext_mod {}

#[tauri::mobile_entry_point]
fn run() {
    // spike shortcut: hardcoded app files dir; production = resolve via Android APIs
    let root = std::path::PathBuf::from("/data/user/0/com.androidspike.app/files/python");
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

    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
