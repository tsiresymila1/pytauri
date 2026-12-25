//! The bridge between Python and Kotlin: `pytauri_wheel.android.AndroidPlugin` calls the
//! `@Command` methods of the classes of `plugin.toml`, through `java/pytauri/Bridge.kt`.
//!
//! It does not go through Tauri, so that it also works in the process of the background
//! tasks, where there is no window. Only Python has access to it, not the page.

use std::{
    collections::HashMap,
    sync::{
        atomic::{AtomicI64, Ordering},
        Mutex, OnceLock,
    },
};

use jni::{
    objects::{GlobalRef, JClass, JString, JValue},
    sys::jlong,
    JNIEnv, JavaVM,
};
use pyo3::{exceptions::PyRuntimeError, prelude::*};
use pytauri_core::tauri_runtime::Runtime;

/// On Android, Tauri sends the calls of the page as JSON, where a `Headers` object becomes
/// `{}`: `pyInvoke` of `pytauri-next` (npm) up to 0.3.1 lost the name of its command.
const HEADERS_TO_JSON: &str =
    "Headers.prototype.toJSON ??= function () { return Object.fromEntries(this) }";

pub fn register(builder: tauri::Builder<Runtime>) -> tauri::Builder<Runtime> {
    builder.plugin(
        tauri::plugin::Builder::<Runtime>::new("pytauri-android")
            .js_init_script(HEADERS_TO_JSON)
            .build(),
    )
}

/// The Java VM, and the class `pytauri.Bridge`: a native thread cannot find it by its name.
static BRIDGE: OnceLock<(JavaVM, GlobalRef)> = OnceLock::new();
/// Name of the Kotlin plugin -> its class: `pytauri.json`.
static PLUGINS: OnceLock<HashMap<String, String>> = OnceLock::new();
/// The Python callbacks of the calls with events.
static CALLBACKS: Mutex<Option<HashMap<i64, Py<PyAny>>>> = Mutex::new(None);
static NEXT_ID: AtomicI64 = AtomicI64::new(1);

pub fn set_plugins(plugins: HashMap<String, String>) {
    let _ = PLUGINS.set(plugins);
}

#[no_mangle]
extern "system" fn Java_pytauri_Native_attach(env: JNIEnv, _: JClass, bridge: JClass) {
    if let (Ok(vm), Ok(bridge)) = (env.get_java_vm(), env.new_global_ref(bridge)) {
        let _ = BRIDGE.set((vm, bridge));
    }
}

#[no_mangle]
extern "system" fn Java_pytauri_Native_event(mut env: JNIEnv, _: JClass, id: jlong, json: JString) {
    let Ok(json) = env.get_string(&json).map(String::from) else {
        return;
    };
    // SAFETY: only asks whether Python runs: an event may come after its end
    if unsafe { pyo3::ffi::Py_IsInitialized() } == 0 {
        return;
    }
    Python::attach(|py| {
        let callback = CALLBACKS
            .lock()
            .unwrap()
            .as_ref()
            .and_then(|c| c.get(&id).map(|f| f.clone_ref(py)));
        if let Some(callback) = callback {
            if let Err(err) = callback.call1(py, (json,)) {
                err.write_unraisable(py, Some(callback.bind(py)));
            }
        }
    });
}

#[no_mangle]
extern "system" fn Java_pytauri_Native_background(_: JNIEnv, _: JClass) {
    crate::start(crate::Mode::Background);
}

/// Call a static method of `pytauri.Bridge` on this thread, which stays attached to Java.
fn with_bridge<T>(
    run: impl FnOnce(&mut JNIEnv, &JClass) -> jni::errors::Result<T>,
) -> Result<T, String> {
    let (vm, bridge) = BRIDGE.get().ok_or("the app is not started")?;
    let mut env = vm
        .attach_current_thread_permanently()
        .map_err(|e| e.to_string())?;
    // SAFETY: `bridge` is a global reference to a class
    let class = unsafe { JClass::from_raw(bridge.as_obj().as_raw()) };
    let mut result = None;
    // the local references of a thread that never returns to Java are not freed otherwise
    let frame = env.with_local_frame(8, |env| {
        result = Some(run(env, &class));
        jni::errors::Result::Ok(())
    });
    if env.exception_check().unwrap_or(false) {
        let _ = env.exception_describe();
        let _ = env.exception_clear();
    }
    frame.map_err(|e| e.to_string())?;
    result.unwrap().map_err(|e| e.to_string())
}

/// Tell the user that the app cannot run.
pub fn show_failure(message: &str) -> Result<(), String> {
    with_bridge(|env, bridge| {
        let message = env.new_string(message)?;
        env.call_static_method(
            bridge,
            "fail",
            "(Ljava/lang/String;)V",
            &[JValue::Object(&message)],
        )?
        .v()
    })
}

/// Give an identifier to `callback`, for `android_call(..., id)`: it gets the JSON of each
/// event, until `android_close(id)`.
#[pyfunction]
pub fn android_listen(callback: Py<PyAny>) -> i64 {
    let id = NEXT_ID.fetch_add(1, Ordering::Relaxed);
    CALLBACKS
        .lock()
        .unwrap()
        .get_or_insert_with(HashMap::new)
        .insert(id, callback);
    id
}

#[pyfunction]
pub fn android_close(py: Python<'_>, id: i64) -> PyResult<()> {
    let callback = CALLBACKS
        .lock()
        .unwrap()
        .as_mut()
        .and_then(|c| c.remove(&id));
    drop(callback); // not while the lock is held: it may run Python code
    py.detach(|| {
        with_bridge(|env, bridge| {
            env.call_static_method(bridge, "close", "(J)V", &[JValue::Long(id)])?
                .v()
        })
    })
    .map_err(PyRuntimeError::new_err)
}

/// Run `command` of the Kotlin plugin `plugin` with a JSON object. Returns the JSON object
/// `{"ok": answer}` or `{"error": message}`.
#[pyfunction]
#[pyo3(signature = (plugin, command, args, id = 0))]
pub fn android_call(
    py: Python<'_>,
    plugin: &str,
    command: &str,
    args: &str,
    id: i64,
) -> PyResult<String> {
    let plugins = PLUGINS.get();
    let Some(class) = plugins.and_then(|p| p.get(plugin)) else {
        let mut known: Vec<_> = plugins.map(|p| p.keys().collect()).unwrap_or_default();
        known.sort();
        return Err(PyRuntimeError::new_err(format!(
            "no Android plugin `{plugin}` in this app, which has {known:?}"
        )));
    };
    py.detach(|| {
        with_bridge(|env, bridge| {
            let class = env.new_string(class)?;
            let command = env.new_string(command)?;
            let args = env.new_string(args)?;
            let answer = env
                .call_static_method(
                    bridge,
                    "call",
                    "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;J)Ljava/lang/String;",
                    &[
                        JValue::Object(&class),
                        JValue::Object(&command),
                        JValue::Object(&args),
                        JValue::Long(id),
                    ],
                )?
                .l()?;
            Ok(env.get_string(&JString::from(answer))?.into())
        })
    })
    .map_err(PyRuntimeError::new_err)
}
