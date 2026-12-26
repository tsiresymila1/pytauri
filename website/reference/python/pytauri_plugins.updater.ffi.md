---
outline: [2, 3]
---

# pytauri_plugins.updater.ffi

Original FFI interface module.

::: warning
All APIs under this module should not be considered stable.
You should use the re-exported APIs under the top-level module.
:::


## Builder <Badge type="info" text="class" /> {#pytauri_plugins-updater-ffi-builder}

```python
class Builder
```

[tauri_plugin_updater::Builder](https://docs.rs/tauri-plugin-updater/latest/tauri_plugin_updater/struct.Builder.html)

### build <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_plugins-updater-ffi-builder-build}

```python
def build(**kwargs: Unpack[BuilderArgs] = {}) -> Plugin
```

## BuilderArgs <Badge type="info" text="class" /> {#pytauri_plugins-updater-ffi-builderargs}

```python
class BuilderArgs
```

**Bases:** `TypedDict`

[tauri_plugin_updater::Builder](https://docs.rs/tauri-plugin-updater/latest/tauri_plugin_updater/struct.Builder.html)
