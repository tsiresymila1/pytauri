# Plugins

## Contents

- Enabling a plugin
- Native plugins (frontend import paths, Python usage)
- Python plugins: store, sql, log, keyring
- Writing a plugin (in-app, or published on PyPI)

## Enabling a plugin

```bash
uv run pytauri-next add <name>      # adds [plugins.<name>] to app.toml
uv run pytauri-next remove <name>
```

```toml
# src-python/my_app/app.toml
[plugins.dialog]                 # empty table = enabled with defaults
[plugins.fs]
requireLiteralLeadingDot = false # keys = the plugin's config
```

An enabled plugin gets `<name>:default` permissions for every window automatically.
Finer permissions (e.g. `"fs:allow-download-write"`, scoped paths) go in
`capabilities/*.toml`. An unknown name in `[plugins]` makes `Commands()` raise at import,
listing the valid names. `[plugins.single-instance]` keeps one running app: launching it
again focuses its first window and emits `second-instance` with `{args, cwd}`.

## Native plugins

Shipped in `pytauri-next-wheel`. Frontend API from the `pytauri-next` npm package; Python
API in `pytauri_plugins.<name>` (snake_case).

| Plugin | Frontend import | Typical use |
|---|---|---|
| `dialog` | `pytauri-next/dialog` | `open`, `save`, `message`, `ask`, `confirm` |
| `notification` | `pytauri-next/notification` | `sendNotification`, `requestPermission` |
| `fs` | `pytauri-next/fs` | `readTextFile`, `writeFile`, `BaseDirectory.AppData` |
| `opener` | `pytauri-next/opener` | `openUrl`, `openPath`, `revealItemInDir` |
| `clipboard-manager` | `pytauri-next/clipboard-manager` | `writeText`, `readText` |
| `http` | `pytauri-next/http` | `fetch` without CORS (allow URLs in capabilities) |
| `shell` | `pytauri-next/shell` | `Command.create(...)` for allowed programs |
| `os` | `pytauri-next/os` | `platform()`, `locale()`, `version()` |
| `process` | `pytauri-next/process` | `exit()`, `relaunch()` |
| `updater` | `pytauri-next/updater` | `checkForUpdate()`, see distribute.md |
| `autostart` | `pytauri-next/autostart` | `enable()`, `isEnabled()` |
| `deep-link` | `pytauri-next/deep-link` | `onOpenUrl` for `my-app://` links |
| `global-shortcut` | `pytauri-next/global-shortcut` | `register("CommandOrControl+Shift+K", cb)` |
| `window-state` | `pytauri-next/window-state` | restores size/position automatically |
| `positioner` | `pytauri-next/positioner` | `moveWindow(Position.TopRight)` |
| `upload` | `pytauri-next/upload` | `upload`, `download` with progress |
| `websocket` | `pytauri-next/websocket` | `WebSocket.connect(url)` |
| `persisted-scope` | none | remembers file access the user granted |

The APIs match the official Tauri 2 plugins (<https://v2.tauri.app/plugin/>), only the
import path differs. Example, both sides:

```ts
import { open } from "pytauri-next/dialog";
const file = await open({ filters: [{ name: "Images", extensions: ["png", "jpg"] }] });
```

```python
from pytauri_plugins.dialog import DialogExt
DialogExt.file(app_handle).pick_file(lambda path: print(path))
```

Prefer doing file/OS work in Python commands when the logic is non-trivial: Python has
the full standard library and no permission setup; use the frontend plugin APIs for
UI-driven things (pickers, notifications, clipboard).

## Python plugins

Shipped in `pytauri-next`; enabled the same way; their commands are namespaced
`<plugin>:<command>` and appear in the generated client in camelCase
(`store:get` → `api.storeGet`).

### store: persistent key-value JSON files (settings, UI state)

```toml
[plugins.store]
# base_dir = "/somewhere"   # default: app data directory
```

| Command | Body | Returns |
|---|---|---|
| `store:get` | `{ path, key }` | value or `null` |
| `store:set` | `{ path, key, value }` | `null` |
| `store:has` / `store:delete` | `{ path, key }` | `boolean` |
| `store:keys` | `{ path }` | `string[]` |
| `store:entries` | `{ path }` | object |
| `store:clear` | `{ path }` | `null` |

`path` is a relative `.json` file (`"settings.json"`). Writes are atomic. To use the same
stores from Python, create it in code instead of `app.toml`:

```python
from pytauri_utils.store import Store
store = Store(); store.install(commands)          # module level
store.set(app_handle, "settings.json", "theme", "dark")
store.get(app_handle, "settings.json", "theme")
```

### sql: SQLite in the app data directory

| Command | Body | Returns |
|---|---|---|
| `sql:execute` | `{ db, query, values? }` | `{ rowsAffected, lastInsertId }` |
| `sql:select` | `{ db, query, values? }` | rows as objects |
| `sql:close` | `{ db }` | `boolean` |

`db` is `"sqlite:app.db"` (relative, no `..`); `values` bind to `?` placeholders (always
bind user input, never format it into SQL). Autocommit; use `BEGIN`/`COMMIT` statements
for transactions. Python side, e.g. migrations in `setup`:

```python
from pytauri_utils.sql import Sql
sql = Sql(); sql.install(commands)
with sql.connection(app_handle, "sqlite:app.db") as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS todo (id INTEGER PRIMARY KEY, title TEXT)")
```

Security: store and sql let the frontend touch any file / run any SQL in their directory.
Fine for a bundled frontend; do not enable them if the app loads remote web content.
For anything with business rules, write dedicated commands instead.

### log: one rotating log file for Python `logging` and the frontend

```toml
[plugins.log]
level = "INFO"      # root logger level; also dir, file, max_bytes, backups
```

Python: just use `logging.getLogger(__name__)`. Frontend: `log:write`
`{ message, level? }` (level `DEBUG`…`CRITICAL`) and `log:tail` `{ lines? }` → `string[]`.
File: `<OS log dir>/<identifier>/app.log` (macOS `~/Library/Logs/<identifier>/`).

### keyring: secrets in the OS keychain

Needs `uv add "pytauri-next[keyring]"`. `[plugins.keyring]` (optional `service`, default
the app identifier). Commands `keyring:get {key}` → value or `null`,
`keyring:set {key, value}`, `keyring:delete {key}`. Use it for tokens and passwords
instead of store/sql.

## Writing a plugin

In-app (group related commands, reuse across apps):

```python
from pytauri_utils.plugin import Plugin

counter = Plugin("counter")          # name: lowercase letters, digits, "-"

@counter.command()
async def increment(body: int) -> int:
    return body + 1

counter.install(commands)            # at module level, next to `commands = Commands()`
```

Install at module level, not inside `main()`: hot reload and `gen-ts` only see commands
registered at import time. `install` raises on duplicated command names.

Configurable plugin: subclass `Plugin`, register bound methods with
`self.command("get")(self.get)` in `__init__`.

Published on PyPI (`pytauri-next-plugin-<name>`): declare a factory in the
`pytauri_next.plugins` entry point group; it receives the keys of `[plugins.<name>]` as
keyword arguments (plus `app_config` if it declares that parameter):

```toml
[project.entry-points."pytauri_next.plugins"]
greeter = "pytauri_next_plugin_greeter:Greeter"
```

Apps then `uv add pytauri-next-plugin-greeter` and `uv run pytauri-next add greeter`.
