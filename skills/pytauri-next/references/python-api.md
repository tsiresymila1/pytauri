# Python API

`pytauri_wheel` re-exports what an app needs: `AppHandle, Background, Channel, Commands,
Emitter, InvokeException, JavaScriptChannelId, Listener, Manager, WebviewWindow, run`.
Everything else comes from `pytauri` (`State`, `EventTarget`, `Event`...), `pytauri.ipc`,
`pytauri.webview`, `pytauri_plugins.*` and `pytauri_utils.*`.
Full API: <https://pytauri-next.vercel.app/reference/python/pytauri>.

## Contents

- Commands: arguments, return values, errors, sync code
- Channels (stream to one call)
- Events (broadcast, both directions)
- Concurrency: long commands, background tasks, lifespan, servers
- State
- Paths and windows
- Exit and errors
- Testing

## Commands

```python
from typing import Annotated
from pydantic import BaseModel, RootModel
from pytauri import State
from pytauri_wheel import AppHandle, Commands, InvokeException, Manager, WebviewWindow

commands = Commands()


class Pair(BaseModel):
    a: float
    b: float


@commands.command()                      # JS name: "divide"
async def divide(body: Pair) -> float:
    if body.b == 0:
        raise InvokeException("division by zero")   # rejects the promise with this text
    return body.a / body.b


@commands.command("data_dir")            # explicit JS name
async def get_data_dir(app_handle: AppHandle) -> str:
    return str(Manager.path(app_handle).app_data_dir())


Number = RootModel[int]

@commands.command()
async def double(body: Number) -> int:   # single value: RootModel; frontend sends 21
    return body.root * 2


@commands.command()
def checksum(body: bytes) -> str:        # `def`: runs in a worker thread, may block
    import hashlib
    return hashlib.sha256(body).hexdigest()
```

- Parameters recognised by name: `body` (payload), `app_handle: AppHandle`,
  `webview_window: WebviewWindow` (the calling window), `headers: Headers`
  (`pytauri.ipc`). Any other parameter must be `Annotated[T, State()]`.
- Body types: Pydantic `BaseModel`, `RootModel[...]`, plain types the plugin layer wraps
  (`int`, `str`, `dict[str, str]`...), or `bytes` for raw data. Invalid payloads are
  rejected before your function runs.
- Binary answer: return `bytes` (`bytearray` and `memoryview` are refused: `bytes(data)`);
  in JS, `pyInvokeBinary()` reads it as a `Uint8Array`.
- Return: anything Pydantic serialises (`str`, numbers, lists, dicts, models) or `bytes`
  (an `ArrayBuffer` in JS). `None` → `null`.
- Errors: `InvokeException(msg)` → promise rejected with `msg`, not logged. Other
  exceptions → rejected (traceback in `dev`, `repr()` in built apps) and logged.
- Async: never call blocking I/O directly inside `async def`; use
  `await anyio.to_thread.run_sync(fn, arg)` or make the command a plain `def`.
- Docstrings of commands become JSDoc in the generated client.

## Channels

A channel streams values to one call (progress, chunks). The frontend creates it and
passes it as the body, or inside the body:

```python
from anyio import sleep
from pydantic import BaseModel, RootModel
from pytauri_wheel import JavaScriptChannelId, WebviewWindow

Progress = RootModel[int]


class Download(BaseModel):
    url: str
    channel: JavaScriptChannelId[Progress]


@commands.command()
async def download(body: Download, webview_window: WebviewWindow) -> None:
    channel = body.channel.channel_on(webview_window.as_ref_webview())
    for pct in range(0, 101, 10):
        channel.send_model(Progress(pct))     # channel.send(b"...") for raw bytes
        await sleep(0.1)
```

```ts
import { Channel } from "pytauri-next";
await api.download({ url, channel: new Channel<number>((pct) => setPct(pct)) });
```

When the whole body is the channel: `body: JavaScriptChannelId[Progress]`, then
`body.channel_on(...)`, and JS calls `api.count(new Channel<number>(cb))`.

## Events

Emit from Python (from anywhere holding an `AppHandle`):

```python
from pydantic import BaseModel
from pytauri import EventTarget
from pytauri_wheel import AppHandle, Emitter


class Tick(BaseModel):
    time: str


def notify(app_handle: AppHandle) -> None:
    Emitter.emit(app_handle, "tick", Tick(time="12:00"))                       # all windows
    Emitter.emit_to(app_handle, EventTarget.WebviewWindow("main"), "tick", Tick(time="12:00"))
```

The payload must be a Pydantic model (`RootModel` for a bare value).

```ts
import { listen, emit } from "pytauri-next";
const unlisten = await listen<{ time: string }>("tick", (e) => console.log(e.payload.time));
// typed: `@commands.event("tick")` on the model, then `gen-ts` writes `events.ts`:
// import { on } from "./client/events"; await on("tick", (e) => e.payload.time);
await emit("ping", { hello: "python" });     // frontend -> Python
```

Listen in Python (handler gets an `Event`; `event.payload` is a JSON string). Handlers run
on the Tauri main thread: keep them short, and hand longer work to the event loop.

```python
from pytauri import Event
from pytauri_wheel import Listener

def setup(app_handle: AppHandle) -> None:
    def on_ping(event: Event) -> None:
        print(event.payload)
    Listener.listen(app_handle, "ping", on_ping)   # also: once, unlisten, listen_any
```

Channel or event? A reply that belongs to one call → channel. Something many parts of
the UI care about, or that happens without a call → event.

## Concurrency: long commands, background tasks, lifespan, servers

One process. Main thread: windows and webviews. One asyncio event loop thread: every
`async def` command, background task, `lifespan` and in-app server. A thread pool:
`def` commands and `anyio.to_thread.run_sync`. Never block the event loop: one blocking
call freezes every command, task and server (measured: a short command waited 1.8 s
behind an `async def` doing `time.sleep(2)`, versus 1 ms when the long command awaited,
was a `def`, or used `to_thread`).

| Long work | Write it as |
|---|---|
| I/O with an async library (httpx, aiosqlite, asyncpg) | `async def` + `await` |
| blocking code (requests, sqlite3, file processing, subprocess.run) | a `def` command, or `await anyio.to_thread.run_sync(fn, arg)` |
| heavy pure-Python CPU work | `to_thread` keeps the app responsive but holds the GIL; NumPy/Pillow release it; free-threaded wheel (3.14t) runs threads in parallel |
| progress to the UI | a `Channel` body: `channel.send_model(Progress(...))` |

```python
from contextlib import asynccontextmanager

import anyio
from pytauri_wheel import AppHandle, Emitter, Manager, run


async def ticker(app_handle: AppHandle) -> None:      # background task: runs on its own
    while True:
        Emitter.emit(app_handle, "tick", Tick(time=now()))
        await anyio.sleep(1)


@asynccontextmanager
async def lifespan(app_handle: AppHandle):            # resources for the whole run
    db = await open_db()
    Manager.manage(app_handle, Services(db=db))       # commands get it with State()
    try:
        yield
    finally:
        await db.close()                              # runs after the tasks stopped


def setup(app_handle: AppHandle) -> None:             # windows exist: tray, menus, listeners
    ...


def main() -> int:
    return run(commands, background=[ticker], lifespan=lifespan, setup=setup, shutdown_timeout=5)
```

- `lifespan` is entered before any command or task runs; an error there makes `run()`
  raise. `setup` (sync or async, not awaited) runs when the windows exist: put window,
  tray and menu code there, resources in `lifespan`.
- A task that fails is logged; the others keep running.
- FastAPI/uvicorn is a background task on the same loop (`pytauri-next new --fastapi`
  generates `server.py`: 127.0.0.1, free port, per-run token). On cancellation call
  `await server.shutdown()` inside `CancelScope(shield=True)`. Routes follow the same
  rules (`async def` must not block).
- On exit (last window closed, `app_handle.exit(code)`, Ctrl+C/SIGTERM/SIGHUP, or a
  restart) running commands and background tasks are cancelled (`CancelledError` at
  their `await`), then `lifespan` exits; `run()` returns `0`, `code`, or `128 + signal`.
  After `shutdown_timeout` (5 s) whatever has not stopped is abandoned with a warning and
  the process exits: do not swallow `CancelledError`; in long `def` commands call
  `anyio.from_thread.check_cancelled()` between steps. Clean up in `finally`; stop child
  processes and your own threads there (they do not stop with the app).
- Restart from Python with `app_handle.request_restart()` in a task or `setup`, not
  inside a command (its answer would hold the cleanup back); the frontend's
  `relaunch()` is fine.

## State

One object per type, registered in `setup`, injected in commands:

```python
from dataclasses import dataclass, field
from typing import Annotated
import anyio
from pytauri import State


@dataclass
class Counter:
    value: int = 0
    lock: anyio.Lock = field(default_factory=anyio.Lock)


def setup(app_handle: AppHandle) -> None:
    Manager.manage(app_handle, Counter())


@commands.command()
async def increment(counter: Annotated[Counter, State()]) -> int:
    async with counter.lock:          # commands run concurrently
        counter.value += 1
        return counter.value
```

Elsewhere: `Manager.state(app_handle, Counter)`. A command invoked before the state is
managed is rejected. Module-level globals also work and survive hot reload less well:
prefer managed state for anything mutable.

## Paths and windows

- `Manager.path(app_handle)`: `app_data_dir()`, `app_config_dir()`, `app_cache_dir()`,
  `app_log_dir()`, `resource_dir()`... Store user data under these, never next to the
  code (installed apps are read-only).
- Windows at startup: `[[app.windows]]` in `app.toml` (see `config.md`). The calling
  window: `webview_window` parameter. Frontend control of windows: `pytauri-next/window`
  (`getCurrentWindow().setTitle(...)`).
- New window from Python: `WebviewWindowBuilder.build(app_handle, "settings",
  WebviewUrl.App("index.html#settings"), title=...)` (`pytauri.webview`, `pytauri`);
  find one with `Manager.get_webview_window(app_handle, label)`. Add its label to the
  capability's `windows` (or `["*"]`), else its calls to Python are refused silently.
  One window only: `Emitter.emit_to(app_handle, EventTarget.WebviewWindow(label), ...)`.
- Files: frontend assets go in the frontend (`src/assets`, `public/`); data files of the
  Python code in the package, read with `Path(__file__).parent / ...`; user files in
  `Manager.path(app_handle).app_data_dir()` (the app is read-only). A disk file in the page:
  `convertFileSrc(path)` from `pytauri-next`, with `[app.security.assetProtocol] enable =
  true, scope = ["$DOWNLOAD/**"]` in `app.toml` (wheel >= 0.9.13).
- One running app: `[plugins.single-instance]`; launching again focuses the first window
  and emits `second-instance` (`{args, cwd}`, Python: `pytauri_wheel.lib.SECOND_INSTANCE`).

## Tray and menus (in `setup`)

```python
from pytauri import Manager, WindowEvent, WindowEventType
from pytauri.menu import Menu, MenuEvent, MenuItem, PredefinedMenuItem
from pytauri.tray import MouseButton, TrayIcon, TrayIconEvent, TrayIconEventType


def setup(app_handle: AppHandle) -> None:
    window = Manager.get_webview_window(app_handle, "main")
    tray = TrayIcon(app_handle)
    tray.set_icon(app_handle.default_window_icon())
    tray.set_menu(Menu.with_items(app_handle, (
        MenuItem.with_id(app_handle, "show", "Show", True),   # (handle, id, text, enabled)
        PredefinedMenuItem.separator(app_handle),
        MenuItem.with_id(app_handle, "quit", "Quit", True),
    )))

    def on_menu(app_handle: AppHandle, event: MenuEvent) -> None:  # event == item id
        if event == "show":
            window.show(); window.set_focus()
        elif event == "quit":
            app_handle.exit(0)

    def on_tray(tray: TrayIcon, event: TrayIconEventType) -> None:
        if isinstance(event, TrayIconEvent.Click) and event.button == MouseButton.Left:
            window.show(); window.set_focus()

    def on_window(event: WindowEventType) -> None:      # close = hide to tray
        if isinstance(event, WindowEvent.CloseRequested):
            event.api.prevent_close(); window.hide()

    tray.on_menu_event(on_menu)
    tray.on_tray_icon_event(on_tray)
    window.on_window_event(on_window)
```

App menu bar: `menu = Menu.default(app_handle)`, `menu.append(Submenu.with_items(app_handle, "Tools", True, (MenuItem.with_id(app_handle, "export", "Export…", True, "CmdOrCtrl+E"),)))`, `menu.set_as_app_menu()`, `app_handle.on_menu_event(handler)`.
Handlers run on the main thread: keep them short (hand long work to a task). On Linux the
tray sends no click events (its menu opens on any click).

## Exit and errors

- `run()` returns when the last window closes (`0`) or on `app_handle.exit(code)` (`code`),
  after the shutdown described in "Concurrency".
- An exception in a command rejects the frontend's call; in a background task it is
  logged; in an event handler (`Listener`, window/menu/tray event, dialog callback) its
  traceback is printed. The app keeps running in all three. In `setup`, `run()` returns 1.

## Testing

```python
# tests/conftest.py
import pytest
from my_app import commands as app_commands

pytest_plugins = ["pytauri_wheel.testing"]  # `app_handle` (a stub) and `e2e_run` fixtures


@pytest.fixture
def commands():
    return app_commands
```

```python
from pytauri_wheel.testing import invoke

def test_greet(commands):
    assert invoke(commands, "greet", {"name": "Ada"}) == "Hello, Ada!"  # JSON in/out
# a rejection raises pytauri.ipc.InvokeException; other params by name: app_handle=app_handle
```

Run with `uv run pytauri-next test`. Bundled-app checks: a driver run as
`<app executable> driver.py <package>` prints one JSON object (boolean checks) as its last
line and exits 0; `pytauri-next build --smoke driver.py` (macOS) or the `e2e_run` fixture
(`PYTAURI_E2E_APP`, `PYTAURI_E2E_DRIVER`).

