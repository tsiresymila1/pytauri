---
outline: [2, 3]
---

# pytauri_plugins.single_instance

[tauri_plugin_single_instance::self](https://docs.rs/tauri-plugin-single-instance/latest/tauri_plugin_single_instance/index.html)

**Submodules**

- [pytauri_plugins.single_instance.ffi](/reference/python/pytauri_plugins.single_instance.ffi)

## init <Badge type="info" text="function" /> {#pytauri_plugins-single_instance-init}

```python
def init(callback: Optional[Callable[[AppHandle, list[str], str], None]], /) -> Plugin
```

[tauri_plugin_single_instance::init](https://docs.rs/tauri-plugin-single-instance/latest/tauri_plugin_single_instance/fn.init.html)

**Parameters**

| Name | Type | Description |
|---|---|---|
| `callback` | Optional[Callable[[AppHandle, list[str], str], None]] | `(app_handle, args, cwd)` |
