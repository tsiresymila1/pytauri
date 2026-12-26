---
outline: [2, 3]
---

# pytauri_plugins.single_instance.ffi

Original FFI interface module.

::: warning
All APIs under this module should not be considered stable.
You should use the re-exported APIs under the top-level module.
:::


## init <Badge type="info" text="function" /> {#pytauri_plugins-single_instance-ffi-init}

```python
def init(callback: Optional[Callable[[AppHandle, list[str], str], None]], /) -> Plugin
```

[tauri_plugin_single_instance::init](https://docs.rs/tauri-plugin-single-instance/latest/tauri_plugin_single_instance/fn.init.html)

**Parameters**

| Name | Type | Description |
|---|---|---|
| `callback` | Optional[Callable[[AppHandle, list[str], str], None]] | `(app_handle, args, cwd)` |
