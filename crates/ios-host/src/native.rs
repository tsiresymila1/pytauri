//! The bridge between Python and Swift: `pytauri_wheel.ios.IosPlugin` calls the commands of
//! the classes of `plugin.toml`, through `swift/Bridge.swift`. Only Python has access to it,
//! not the page.

use std::{
    collections::HashMap,
    ffi::{c_char, CStr, CString},
    sync::{
        atomic::{AtomicI64, Ordering},
        Mutex, OnceLock,
    },
};

use pyo3::{exceptions::PyRuntimeError, prelude::*};

/// Answers `{"ok": ...}` or `{"error": ...}`, allocated by `malloc`.
type Call = extern "C" fn(*const c_char, *const c_char, *const c_char, i64) -> *mut c_char;
type Close = extern "C" fn(i64);

static BRIDGE: OnceLock<(Call, Close)> = OnceLock::new();
/// The Python callbacks of the calls with events.
static CALLBACKS: Mutex<Option<HashMap<i64, Py<PyAny>>>> = Mutex::new(None);
static NEXT_ID: AtomicI64 = AtomicI64::new(1);

/// Called by `main.swift` before `pytauri_start`.
#[no_mangle]
extern "C" fn pytauri_set_bridge(call: Call, close: Close) {
    let _ = BRIDGE.set((call, close));
}

/// An event of the call `id`, for Python; from any thread.
///
/// # Safety
///
/// `json` is a NUL-terminated string.
#[no_mangle]
unsafe extern "C" fn pytauri_event(id: i64, json: *const c_char) {
    // SAFETY: see above; and it only asks whether Python runs
    let json = unsafe { CStr::from_ptr(json) }.to_string_lossy();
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

fn bridge() -> PyResult<(Call, Close)> {
    BRIDGE
        .get()
        .copied()
        .ok_or_else(|| PyRuntimeError::new_err("the app is not started"))
}

/// Give an identifier to `callback`, for `ios_call(..., id)`: it gets the JSON of each event,
/// until `ios_close(id)`.
#[pyfunction]
pub fn ios_listen(callback: Py<PyAny>) -> i64 {
    let id = NEXT_ID.fetch_add(1, Ordering::Relaxed);
    CALLBACKS
        .lock()
        .unwrap()
        .get_or_insert_with(HashMap::new)
        .insert(id, callback);
    id
}

#[pyfunction]
pub fn ios_close(py: Python<'_>, id: i64) -> PyResult<()> {
    let callback = CALLBACKS
        .lock()
        .unwrap()
        .as_mut()
        .and_then(|c| c.remove(&id));
    drop(callback); // not while the lock is held: it may run Python code
    let (_, close) = bridge()?;
    py.detach(|| close(id));
    Ok(())
}

/// Run `command` of the Swift plugin `plugin` with a JSON object. Returns the JSON object
/// `{"ok": answer}` or `{"error": message}`.
#[pyfunction]
#[pyo3(signature = (plugin, command, args, id = 0))]
pub fn ios_call(
    py: Python<'_>,
    plugin: CString,
    command: CString,
    args: CString,
    id: i64,
) -> PyResult<String> {
    let (call, _) = bridge()?;
    Ok(py.detach(|| {
        let answer = call(plugin.as_ptr(), command.as_ptr(), args.as_ptr(), id);
        // SAFETY: `Bridge.swift` gives a string made by `strdup`, once
        unsafe {
            let text = CStr::from_ptr(answer).to_string_lossy().into_owned();
            libc::free(answer.cast());
            text
        }
    }))
}
