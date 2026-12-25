//! Kotlin plugins of the app (`android/plugin.toml` in a Python package), called from
//! Python with `pytauri_wheel.android.AndroidPlugin`. Only from Python: no permission is
//! declared for them, so the page cannot call them directly.

use std::{collections::BTreeMap, sync::Mutex};

use pyo3::{exceptions::PyRuntimeError, prelude::*};
use pytauri_core::tauri_runtime::Runtime;
use serde_json::Value;
use tauri::{
    ipc::{Channel, InvokeResponseBody},
    plugin::PluginHandle,
};

// `PLUGINS: &[(name, Kotlin package, class)]`, written by the CLI
include!("../native-plugins.rs");

static HANDLES: Mutex<BTreeMap<&str, PluginHandle<Runtime>>> = Mutex::new(BTreeMap::new());

/// On Android, Tauri sends the calls of the page as JSON, where a `Headers` object becomes
/// `{}`: `pyInvoke` of `pytauri-next` (npm) up to 0.3.1 lost the name of its command.
const HEADERS_TO_JSON: &str =
    "Headers.prototype.toJSON ??= function () { return Object.fromEntries(this) }";

/// Load each Kotlin plugin with the app.
pub fn register(builder: tauri::Builder<Runtime>) -> tauri::Builder<Runtime> {
    let mut builder = builder.plugin(
        tauri::plugin::Builder::<Runtime>::new("pytauri-android")
            .js_init_script(HEADERS_TO_JSON)
            .build(),
    );
    for &(name, package, class) in PLUGINS {
        let plugin = tauri::plugin::Builder::<Runtime>::new(name)
            .setup(move |_app, api| {
                let handle = api.register_android_plugin(package, class)?;
                HANDLES.lock().unwrap().insert(name, handle);
                Ok(())
            })
            .build();
        builder = builder.plugin(plugin);
    }
    builder
}

/// Run `command` of the Kotlin plugin `plugin` with a JSON object, and wait for its JSON
/// answer. `on_event` gets the JSON sent to the `Channel` named `channel` of the arguments.
#[pyfunction]
#[pyo3(signature = (plugin, command, payload, on_event = None))]
pub fn android_call(
    py: Python<'_>,
    plugin: &str,
    command: &str,
    payload: &str,
    on_event: Option<Py<PyAny>>,
) -> PyResult<String> {
    let handle = HANDLES.lock().unwrap().get(plugin).cloned();
    let Some(handle) = handle else {
        let known: Vec<_> = PLUGINS.iter().map(|p| p.0).collect();
        return Err(PyRuntimeError::new_err(format!(
            "no Android plugin `{plugin}` (or the app is not started); this app has {known:?}"
        )));
    };
    let mut args: Value = serde_json::from_str(payload)
        .map_err(|e| PyRuntimeError::new_err(format!("invalid payload: {e}")))?;
    if let Some(callback) = on_event {
        let channel = Channel::<Value>::new(move |body| {
            if let InvokeResponseBody::Json(json) = body {
                Python::attach(|py| {
                    if let Err(err) = callback.call1(py, (json,)) {
                        err.write_unraisable(py, Some(callback.bind(py)));
                    }
                });
            }
            Ok(())
        });
        args["channel"] = serde_json::to_value(&channel)
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
    }
    py.detach(|| handle.run_mobile_plugin::<Value>(command, args))
        .map(|answer| answer.to_string())
        .map_err(|e| PyRuntimeError::new_err(e.to_string()))
}
