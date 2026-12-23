---
name: pytauri-next
description: Build desktop apps with Python and a web frontend using PyTauri Next (pytauri-next, pytauri-next-wheel, pytauri-next-cli, the `pytauri-next` npm package) on Tauri 2, without Rust. Use this skill whenever the user wants to create, extend, debug, package or ship a PyTauri / pytauri-next app, a Python desktop app with a React/Vue/Svelte/Solid/Preact/vanilla UI, or asks about `pytauri-next new|init|dev|build|bundle|add|gen-ts|icon|signer`, `app.toml`, `pyInvoke`, Python commands called from JavaScript, events or channels between Python and the frontend, built-in plugins (dialog, fs, notification, updater, store, sql, log, keyring...), `.dmg`/`.deb`/AppImage/Windows installers of a Python app, or auto-updates, even if they only say "Tauri with Python" or "an Electron alternative in Python".
---

# PyTauri Next

PyTauri Next runs a web frontend in the system webview (Tauri 2) and your app logic in
**Python, in the same process**: the frontend calls Python functions ("commands") with
`pyInvoke`, Python pushes data back with events and channels. Users install it with
`pip`/`uv`; **no Rust toolchain** is needed. Docs: <https://pytauri-next.vercel.app/>.

| Package | Role |
|---|---|
| `pytauri-next-wheel` (PyPI) | precompiled runtime; brings `pytauri-next` (the Python API) |
| `pytauri-next-cli` (PyPI) | the `pytauri-next` command: new, dev, build, add... |
| `pytauri-next` (npm) | frontend API: `pyInvoke`, `Channel`, `listen`, `pytauri-next/<plugin>` |

Requirements: Python ≥ 3.10, [uv](https://docs.astral.sh/uv/), Node.js. On Linux:
`libwebkit2gtk-4.1-0 libgtk-3-0`. Windows needs WebView2 (preinstalled on 10/11).

## Workflow

### 1. Create the project

New project (frontend scaffolded by create-vite, Python app added):

```bash
uvx pytauri-next-cli new my-app -t react-ts -m npm -y
cd my-app && npm install && uv sync
```

Templates: `vanilla react vue svelte solid preact`, each also `-ts`. Managers: `npm pnpm
yarn bun`. `-y` skips the questions: pass it when running non-interactively, otherwise
the command waits for input.

Existing web frontend: run `uvx pytauri-next-cli init --ci` in it (options
`--frontend-dist`, `--dev-url`, `--before-dev-command`, `--before-build-command`).

### 2. Know the layout

```text
my-app/
├── package.json, index.html, vite.config.ts, src/   # the frontend
│   └── src/client/          # GENERATED typed client of the commands: do not edit
├── pyproject.toml           # Python project + [tool.pytauri-next]
└── src-python/my_app/       # the Python package (like src-tauri/)
    ├── __init__.py          # commands, background tasks, main()
    ├── app.toml             # app config: windows, build commands, plugins, bundle
    ├── capabilities/default.toml   # permissions of the frontend
    ├── icons/               # app icons
    └── frontend/            # built frontend (by `build`, git-ignored, shipped in the wheel)
```

### 3. Write the backend

```python
# src-python/my_app/__init__.py
from pydantic import BaseModel
from pytauri_wheel import AppHandle, Commands, Emitter, run

commands = Commands()   # module level, in the package next to app.toml


class Person(BaseModel):
    name: str


@commands.command()
async def greet(body: Person) -> str:
    return f"Hello, {body.name}!"


async def ticker(app_handle: AppHandle) -> None:   # background task
    ...


def main() -> int:
    return run(commands, background=[ticker])
```

Rules that matter (each one is a common source of bugs):

- Import `Commands` and `run` from **`pytauri_wheel`**. Its `Commands()` finds
  `app.toml` next to the calling module, installs the Python plugins enabled there and
  records types for the TypeScript client. `pytauri.Commands` does none of that.
- The payload parameter must be named **`body`**; annotate it with a Pydantic model
  (or `RootModel[int]`, `bytes`...). Other parameters are injected **by name**:
  `app_handle: AppHandle`, `webview_window: WebviewWindow`, `headers`, or any name
  annotated `Annotated[T, State()]`.
- Raise `InvokeException("message")` for errors meant for the UI; any other exception
  also rejects the JS promise (with a traceback in dev, `repr()` in built apps).
- Commands run on an asyncio loop: never block it. Use a plain `def` command (run in a
  worker thread) or `await anyio.to_thread.run_sync(fn)` for blocking work.
- One-time setup (state, listeners, migrations): `run(commands, setup=fn)` where
  `fn(app_handle)` may be async. Long-running loops: `background=[...]`, cancelled on exit.

Details, channels, events, state: read `references/python-api.md`.

### 4. Call it from the frontend

Prefer the generated typed client (kept in sync by `dev`, `build`, `gen-ts`):

```ts
import * as api from "./client/apiClient";
import { Channel, listen } from "pytauri-next";

const msg = await api.greet({ name: "Ada" });            // typed from the Pydantic model
await api.count(new Channel<number>((n) => setN(n)));    // streaming channel
const unlisten = await listen<{ time: string }>("tick", (e) => setTime(e.payload.time));
```

Untyped equivalent: `pyInvoke<string>("greet", { name: "Ada" })` from `"pytauri-next"`.
Import everything frontend-side from `pytauri-next` and `pytauri-next/<module>`
(`/window`, `/dialog`, `/fs`...), not from `@tauri-apps/*`, so versions stay matched.

### 5. Add features with plugins

```bash
uv run pytauri-next add dialog      # writes [plugins.dialog] in app.toml
```

Each `[plugins.<name>]` table enables a plugin, grants its default permissions and
passes its keys as config. Native: `dialog notification fs opener clipboard-manager
http shell os process updater autostart deep-link global-shortcut window-state
positioner upload websocket persisted-scope`. Python: `store sql log keyring`
(`keyring` needs `uv add "pytauri-next[keyring]"`). Commands of Python plugins appear in
the client (`api.storeGet`, `api.sqlSelect`...). Usage of each, and writing your own:
`references/plugins.md`.

Only add a plugin the task needs: each one widens what the frontend may do.

### 6. Run in development

```bash
uv run pytauri-next dev           # dev server + app, hot reload
```

Saving a `.py` file reloads the changed modules **inside the running app** (windows and
UI state kept); Vite HMR handles the frontend; editing `app.toml` or `capabilities/`
restarts the app. Changes to `main()` or `run(...)` arguments need `--cold` (restart on
every `.py` change) or a manual restart. `--debug` waits for a debugpy debugger on port
5678 (VS Code: "Attach to pytauri-next dev").

### 7. Build and ship

```bash
uv run pytauri-next icon logo.png   # all icon sizes from one square PNG (1024px)
uv run pytauri-next build           # frontend, target/wheels/*.whl, target/bundle/*
```

Bundles embed Python, so users need nothing installed: macOS `app,dmg`; Linux
`deb,appimage,rpm`; Windows `app,nsis,msi` (`-b` to choose, `--no-bundle` for the wheel
only). Each OS builds its own bundles: use a CI matrix for all three. Code signing,
auto-updates (`signer generate`, `[plugins.updater]`), CI workflow:
`references/distribute.md`.

## Verify your work

You usually cannot see the window, so check what can be checked headlessly:

1. `uv run python -c "import my_app"`: the package imports (syntax, imports, plugin
   names in `app.toml`; unknown plugins raise here).
2. `uv run pytauri-next gen-ts` then `npx tsc --noEmit` (or `npm run build`): the
   frontend matches the commands' types.
3. `uv run pytauri-next info`: environment, versions, resolved config.
4. Tell the user to run `uv run pytauri-next dev` to try the UI, and what to click.

## Reference files

| File | Read it when |
|---|---|
| `references/python-api.md` | writing commands, channels, events, state, windows, setup, exit and errors, tests |
| `references/plugins.md` | using a built-in plugin, store/sql/log/keyring, writing a plugin |
| `references/config.md` | editing `app.toml`, capabilities, `[tool.pytauri-next]` |
| `references/distribute.md` | building installers, icons, signing, updates, CI |
| `references/cli.md` | exact flags of every `pytauri-next` command |
