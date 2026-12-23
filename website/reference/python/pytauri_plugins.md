---
outline: [2, 3]
---

# pytauri_plugins

This module provides [pytauri/tauri plugins](https://github.com/tauri-apps/plugins-workspace).

Currently, it is distributed as part of the [`pytauri`](https://pypi.org/project/pytauri/) package on PyPI.
Therefore, running `pip install pytauri` will also install this module.

**Submodules**

- [pytauri_plugins.autostart](/reference/python/pytauri_plugins.autostart)
- [pytauri_plugins.clipboard_manager](/reference/python/pytauri_plugins.clipboard_manager)
- [pytauri_plugins.deep_link](/reference/python/pytauri_plugins.deep_link)
- [pytauri_plugins.dialog](/reference/python/pytauri_plugins.dialog)
- [pytauri_plugins.fs](/reference/python/pytauri_plugins.fs)
- [pytauri_plugins.global_shortcut](/reference/python/pytauri_plugins.global_shortcut)
- [pytauri_plugins.http](/reference/python/pytauri_plugins.http)
- [pytauri_plugins.notification](/reference/python/pytauri_plugins.notification)
- [pytauri_plugins.opener](/reference/python/pytauri_plugins.opener)
- [pytauri_plugins.os](/reference/python/pytauri_plugins.os)
- [pytauri_plugins.persisted_scope](/reference/python/pytauri_plugins.persisted_scope)
- [pytauri_plugins.positioner](/reference/python/pytauri_plugins.positioner)
- [pytauri_plugins.process](/reference/python/pytauri_plugins.process)
- [pytauri_plugins.shell](/reference/python/pytauri_plugins.shell)
- [pytauri_plugins.single_instance](/reference/python/pytauri_plugins.single_instance)
- [pytauri_plugins.updater](/reference/python/pytauri_plugins.updater)
- [pytauri_plugins.upload](/reference/python/pytauri_plugins.upload)
- [pytauri_plugins.websocket](/reference/python/pytauri_plugins.websocket)
- [pytauri_plugins.window_state](/reference/python/pytauri_plugins.window_state)

## PLUGIN_AUTOSTART <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_autostart}

```python
PLUGIN_AUTOSTART: Final[bool] = _pytauri_plugins_mod.PLUGIN_AUTOSTART
```

Whether the `plugin-autostart` feature is enabled.

## PLUGIN_CLIPBOARD_MANAGER <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_clipboard_manager}

```python
PLUGIN_CLIPBOARD_MANAGER: Final[bool] = _pytauri_plugins_mod.PLUGIN_CLIPBOARD_MANAGER
```

Whether the `plugin-clipboard-manager` feature is enabled.

## PLUGIN_DEEP_LINK <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_deep_link}

```python
PLUGIN_DEEP_LINK: Final[bool] = _pytauri_plugins_mod.PLUGIN_DEEP_LINK
```

Whether the `plugin-deep-link` feature is enabled.

## PLUGIN_DIALOG <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_dialog}

```python
PLUGIN_DIALOG: Final[bool] = _pytauri_plugins_mod.PLUGIN_DIALOG
```

Whether the `plugin-dialog` feature is enabled.

## PLUGIN_FS <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_fs}

```python
PLUGIN_FS: Final[bool] = _pytauri_plugins_mod.PLUGIN_FS
```

Whether the `plugin-fs` feature is enabled.

## PLUGIN_GLOBAL_SHORTCUT <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_global_shortcut}

```python
PLUGIN_GLOBAL_SHORTCUT: Final[bool] = _pytauri_plugins_mod.PLUGIN_GLOBAL_SHORTCUT
```

Whether the `plugin-global-shortcut` feature is enabled.

## PLUGIN_HTTP <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_http}

```python
PLUGIN_HTTP: Final[bool] = _pytauri_plugins_mod.PLUGIN_HTTP
```

Whether the `plugin-http` feature is enabled.

## PLUGIN_NOTIFICATION <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_notification}

```python
PLUGIN_NOTIFICATION: Final[bool] = _pytauri_plugins_mod.PLUGIN_NOTIFICATION
```

Whether the `plugin-notification` feature is enabled.

## PLUGIN_OPENER <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_opener}

```python
PLUGIN_OPENER: Final[bool] = _pytauri_plugins_mod.PLUGIN_OPENER
```

Whether the `plugin-opener` feature is enabled.

## PLUGIN_OS <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_os}

```python
PLUGIN_OS: Final[bool] = _pytauri_plugins_mod.PLUGIN_OS
```

Whether the `plugin-os` feature is enabled.

## PLUGIN_PERSISTED_SCOPE <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_persisted_scope}

```python
PLUGIN_PERSISTED_SCOPE: Final[bool] = _pytauri_plugins_mod.PLUGIN_PERSISTED_SCOPE
```

Whether the `plugin-persisted-scope` feature is enabled.

## PLUGIN_POSITIONER <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_positioner}

```python
PLUGIN_POSITIONER: Final[bool] = _pytauri_plugins_mod.PLUGIN_POSITIONER
```

Whether the `plugin-positioner` feature is enabled.

## PLUGIN_PROCESS <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_process}

```python
PLUGIN_PROCESS: Final[bool] = _pytauri_plugins_mod.PLUGIN_PROCESS
```

Whether the `plugin-process` feature is enabled.

## PLUGIN_SHELL <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_shell}

```python
PLUGIN_SHELL: Final[bool] = _pytauri_plugins_mod.PLUGIN_SHELL
```

Whether the `plugin-shell` feature is enabled.

## PLUGIN_SINGLE_INSTANCE <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_single_instance}

```python
PLUGIN_SINGLE_INSTANCE: Final[bool] = _pytauri_plugins_mod.PLUGIN_SINGLE_INSTANCE
```

Whether the `plugin-single-instance` feature is enabled.

## PLUGIN_UPDATER <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_updater}

```python
PLUGIN_UPDATER: Final[bool] = _pytauri_plugins_mod.PLUGIN_UPDATER
```

Whether the `plugin-updater` feature is enabled.

## PLUGIN_UPLOAD <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_upload}

```python
PLUGIN_UPLOAD: Final[bool] = _pytauri_plugins_mod.PLUGIN_UPLOAD
```

Whether the `plugin-upload` feature is enabled.

## PLUGIN_WEBSOCKET <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_websocket}

```python
PLUGIN_WEBSOCKET: Final[bool] = _pytauri_plugins_mod.PLUGIN_WEBSOCKET
```

Whether the `plugin-websocket` feature is enabled.

## PLUGIN_WINDOW_STATE <Badge type="info" text="attribute" /> {#pytauri_plugins-plugin_window_state}

```python
PLUGIN_WINDOW_STATE: Final[bool] = _pytauri_plugins_mod.PLUGIN_WINDOW_STATE
```

Whether the `plugin-window-state` feature is enabled.
