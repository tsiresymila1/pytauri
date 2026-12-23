// Spike: CPython embedded in a Tauri Android app.
//
// Python runs first, in-process, then the Tauri app starts. Python is
// standalone: its stdlib lives in the app files dir (see scripts in the spike notes).

use pytauri::standalone::{PythonInterpreterBuilder, PythonInterpreterEnv, PythonScript};
use pyo3::wrap_pymodule;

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
