---
outline: [2, 3]
---

# pytauri_plugins.autostart.ffi

Original FFI interface module.

::: warning
All APIs under this module should not be considered stable.
You should use the re-exported APIs under the top-level module.
:::


## MacosLauncher <Badge type="info" text="class" /> {#pytauri_plugins-autostart-ffi-macoslauncher}

```python
class MacosLauncher
```

**Bases:** `Enum`

[tauri_plugin_autostart::MacosLauncher](https://docs.rs/tauri-plugin-autostart/latest/tauri_plugin_autostart/enum.MacosLauncher.html)

### LaunchAgent <Badge type="info" text="attribute" /> {#pytauri_plugins-autostart-ffi-macoslauncher-launchagent}

```python
LaunchAgent = auto()
```

### AppleScript <Badge type="info" text="attribute" /> {#pytauri_plugins-autostart-ffi-macoslauncher-applescript}

```python
AppleScript = auto()
```

## init <Badge type="info" text="function" /> {#pytauri_plugins-autostart-ffi-init}

```python
def init(
    macos_launcher: MacosLauncher = MacosLauncher.LaunchAgent,
    args: Optional[Sequence[str]] = None,
) -> Plugin
```

[tauri_plugin_autostart::init](https://docs.rs/tauri-plugin-autostart/latest/tauri_plugin_autostart/fn.init.html)
