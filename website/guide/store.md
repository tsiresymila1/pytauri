# Store

`pytauri_utils.store.Store` keeps **persistent key-value stores**: settings, recent
files, UI state... Each store is a JSON file in the app data directory, shared by the
frontend and Python. Every change is written to disk right away (atomically).

## Install

```bash
uv run pytauri-next add store
```

It enables the plugin in `app.toml` (keys of the table are passed to `Store(...)`):

```toml [src-python/my_app/app.toml]
[plugins.store]
# base_dir = "/somewhere/else"   # default: the app data directory
```

To use the stores from Python too, create the plugin in code instead:

```python [src-python/my_app/__init__.py]
from pytauri_utils.store import Store

store = Store()
store.install(commands)  # adds the `store:*` commands
```

## From the frontend

```ts
import { pyInvoke } from "pytauri-next";

const path = "settings.json"; // relative to the app data directory

await pyInvoke("store:set", { path, key: "theme", value: "dark" });
const theme = await pyInvoke<string | null>("store:get", { path, key: "theme" });
```

| Command | Body | Returns |
|---|---|---|
| `store:get` | `{ path, key }` | the value, or `null` |
| `store:set` | `{ path, key, value }` | `null`; `value` is any JSON value |
| `store:has` | `{ path, key }` | `boolean` |
| `store:delete` | `{ path, key }` | `true` if the key was there |
| `store:keys` | `{ path }` | `string[]` |
| `store:entries` | `{ path }` | the whole store, as an object |
| `store:clear` | `{ path }` | `null` |

`path` must be a relative `.json` file, without `..`.

## From Python

The same stores, from commands or background tasks:

```python
store.set(app_handle, "settings.json", "theme", "dark")
theme = store.get(app_handle, "settings.json", "theme")
everything = store.entries(app_handle, "settings.json")
```

`Store(base_dir=Path(...))` keeps the stores elsewhere than the app data directory (then
`app_handle` can be `None`). `Store("prefs")` names the commands `prefs:*`.

API: [`pytauri_utils.store`](/reference/python/pytauri_utils.store).

