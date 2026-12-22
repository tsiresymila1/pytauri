# Built-in Plugins

`pytauri-next-wheel` ships native plugins, ready to use: nothing to compile, nothing to
write in Rust. Enable one with a `[plugins.<name>]` table in `app.toml`, then call it
from the frontend (its JavaScript API) or from Python (`pytauri_plugins`).

## Enable a plugin

```bash
uv run pytauri-next add dialog
```

It adds the table to `app.toml` and installs the plugin's JavaScript API with your
package manager:

```toml title="src-python/my_app/app.toml"
[plugins.dialog]          # an empty table enables the plugin

[plugins.fs]
requireLiteralLeadingDot = false   # keys inside the table configure the plugin
```

Every enabled plugin gets its **default permissions** for every window, so it works
right away. Grant finer permissions in `capabilities/` (e.g. `"fs:allow-download-write"`).
`pytauri-next remove <name>` disables it again.

`main()` passes the enabled plugins to the app (projects made by `pytauri-next new`
already do):

```python
from pytauri_wheel.lib import builder_factory, context_factory, plugins

app = builder_factory().build(
    context=context_factory(APP_DIR),
    invoke_handler=commands.generate_handler(portal),
    plugins=plugins(APP_DIR),
)
```

## Available plugins

| Plugin | What it does | JavaScript API |
|---|---|---|
| `autostart` | launch the app at login | `@tauri-apps/plugin-autostart` |
| `clipboard-manager` | read and write the clipboard | `@tauri-apps/plugin-clipboard-manager` |
| `deep-link` | open the app from `my-app://` links | `@tauri-apps/plugin-deep-link` |
| `dialog` | open / save / message dialogs | `@tauri-apps/plugin-dialog` |
| `fs` | read and write files, in allowed directories | `@tauri-apps/plugin-fs` |
| `global-shortcut` | system-wide keyboard shortcuts | `@tauri-apps/plugin-global-shortcut` |
| `http` | HTTP requests from the frontend, without CORS | `@tauri-apps/plugin-http` |
| `notification` | system notifications | `@tauri-apps/plugin-notification` |
| `opener` | open URLs and files with the default app | `@tauri-apps/plugin-opener` |
| `os` | OS name, version, locale... | `@tauri-apps/plugin-os` |
| `persisted-scope` | remember the file access granted by the user | — |
| `positioner` | move windows to well-known places | `@tauri-apps/plugin-positioner` |
| `process` | exit or restart the app | `@tauri-apps/plugin-process` |
| `shell` | run allowed programs | `@tauri-apps/plugin-shell` |
| `updater` | in-app updates (needs `pubkey` and `endpoints` in its table) | `@tauri-apps/plugin-updater` |
| `upload` | upload and download files with progress | `@tauri-apps/plugin-upload` |
| `websocket` | WebSocket client | `@tauri-apps/plugin-websocket` |
| `window-state` | restore window sizes and positions | `@tauri-apps/plugin-window-state` |

The JavaScript packages keep their upstream names.

## Example: a file dialog

```ts
import { open } from "@tauri-apps/plugin-dialog";

const file = await open({ filters: [{ name: "Images", extensions: ["png", "jpg"] }] });
```

From Python, the same plugin is in `pytauri_plugins`:

```python
from pytauri_plugins.dialog import DialogExt

DialogExt.file(app_handle).pick_file(lambda path: print(path))
```

## Plugins written in Python

`pytauri-next` includes Python plugins too:

| Plugin | What it does |
|---|---|
| `store` | persistent JSON key-value stores ([Store](store.md)) |
| `sql` | SQLite databases ([SQL plugin](sql.md)) |
| `log` | a rotating log file for Python's `logging` and the frontend (`log:write`, `log:tail`), in the OS's log directory; options `level`, `dir`, `max_bytes`, `backups` |
| `keyring` | secrets in the OS keychain (`keyring:get/set/delete`); needs `pytauri-next[keyring]` |

`[plugins.store]`, `[plugins.log]`... enable them; so do the tables of
[Python plugins published on PyPI](python-plugins.md#publish-it-on-pypi). Their
commands are added to your `commands` by `plugins(APP_DIR, commands)`, which new
projects call next to `commands`.
