---
outline: [2, 3]
---

# pytauri_wheel.lib

PyTauri precompiled wheels.

**Usage**

`pytauri-wheel` provides precompiled [`pytauri.EXT_MOD`](/reference/python/pytauri#pytauri-ext_mod) for [pytauri][],
which means you can normally use the `pytauri` API, except for the following APIs provided by `pytauri-wheel`:

- [`pytauri.builder_factory`](/reference/python/pytauri#pytauri-builder_factory) -> [`pytauri_wheel.lib.builder_factory`](/reference/python/pytauri_wheel.lib#pytauri_wheel-lib-builder_factory)
- [`pytauri.context_factory`](/reference/python/pytauri#pytauri-context_factory) -> [`pytauri_wheel.lib.context_factory`](/reference/python/pytauri_wheel.lib#pytauri_wheel-lib-context_factory)

## APP_CONFIG <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-app_config}

```python
APP_CONFIG = 'app.toml'
```

The app config file, next to `capabilities/`: the config schema of
<https://schema.tauri.app/config/2>, where each `[plugins.<name>]` table also
enables that built-in plugin (see [`pytauri_wheel.lib.plugins`](/reference/python/pytauri_wheel.lib#pytauri_wheel-lib-plugins)).

## PLUGIN_ENTRY_POINTS <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-plugin_entry_points}

```python
PLUGIN_ENTRY_POINTS = 'pytauri_next.plugins'
```

Entry point group of Python plugins: `name = "module:factory"`, where `factory(**config)`
returns a [`pytauri_utils.plugin.Plugin`](/reference/python/pytauri_utils.plugin#pytauri_utils-plugin-plugin) (e.g. `store = "pytauri_utils.store:Store"`).

## AppHandle <Badge type="info" text="class" /> {#pytauri_wheel-lib-apphandle}

```python
class AppHandle
```

[tauri::AppHandle](https://docs.rs/tauri/latest/tauri/app/struct.AppHandle.html)

### run_on_main_thread <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-run_on_main_thread}

```python
def run_on_main_thread(handler: Callable[[], object], /) -> None
```

Runs the given closure on the main thread.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### plugin <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-plugin}

```python
def plugin(plugin: Plugin, /) -> None
```

### remove_plugin <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-remove_plugin}

```python
def remove_plugin(plugin: str, /) -> bool
```

### exit <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-exit}

```python
def exit(exit_code: int, /) -> None
```

### restart <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-restart}

```python
def restart() -> Never
```

### request_restart <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-request_restart}

```python
def request_restart() -> None
```

### set_dock_visibility <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-set_dock_visibility}

```python
def set_dock_visibility(visible: bool, /) -> None
```

### on_menu_event <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-on_menu_event}

```python
def on_menu_event(handler: Callable[[Self, MenuEvent], None], /) -> None
```

Registers a global menu event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### on_tray_icon_event <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-on_tray_icon_event}

```python
def on_tray_icon_event(handler: Callable[[Self, TrayIconEventType], None], /) -> None
```

Registers a global tray icon menu event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### tray_by_id <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-tray_by_id}

```python
def tray_by_id(id: str, /) -> Optional[TrayIcon]
```

### remove_tray_by_id <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-remove_tray_by_id}

```python
def remove_tray_by_id(id: str, /) -> Optional[TrayIcon]
```

### config <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-config}

```python
def config() -> _ConfigInto
```

### primary_monitor <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-primary_monitor}

```python
def primary_monitor() -> Optional[Monitor]
```

### monitor_from_point <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-monitor_from_point}

```python
def monitor_from_point(x: float, y: float, /) -> Optional[Monitor]
```

### available_monitors <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-available_monitors}

```python
def available_monitors() -> list[Monitor]
```

### cursor_position <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-cursor_position}

```python
def cursor_position() -> _PhysicalPositionF64
```

### set_theme <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-set_theme}

```python
def set_theme(theme: Optional[Theme], /) -> None
```

### default_window_icon <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-default_window_icon}

```python
def default_window_icon() -> Optional[Image]
```

Returns the default window icon.

::: warning
Each time you call this function, a new image instance will be created.
So you should cache the result if you need to use it multiple times.
:::


### menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-menu}

```python
def menu() -> Optional[Menu]
```

### set_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-set_menu}

```python
def set_menu(menu: Menu, /) -> Optional[Menu]
```

### remove_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-remove_menu}

```python
def remove_menu() -> Optional[Menu]
```

### hide_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-hide_menu}

```python
def hide_menu() -> None
```

### show_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-show_menu}

```python
def show_menu() -> None
```

### cleanup_before_exit <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-cleanup_before_exit}

```python
def cleanup_before_exit() -> None
```

### invoke_key <Badge type="info" text="method" /> {#pytauri_wheel-lib-apphandle-invoke_key}

```python
def invoke_key() -> str
```

## Background <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-background}

```python
Background = Callable[[AppHandle], Awaitable[Any]]
```

A background task: `async def task(app_handle) -> ...`.

## Channel <Badge type="info" text="class" /> {#pytauri_wheel-lib-channel}

```python
Channel(ffi_channel: _FFIChannel, /)
```

**Bases:** `Generic[_ModelTypeVar]`

This class is a wrapper around [`pytauri.ffi.ipc.Channel`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-channel).

It adds the following methods:

- [send_model](/reference/python/pytauri.ipc#pytauri-ipc-channel-send_model)

**Examples**

See [JavaScriptChannelId][pytauri.ipc.JavaScriptChannelId--examples]

### id <Badge type="info" text="method" /> {#pytauri_wheel-lib-channel-id}

```python
def id() -> int
```

See [`pytauri.ffi.ipc.Channel.id`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-channel-id).

### send <Badge type="info" text="method" /> {#pytauri_wheel-lib-channel-send}

```python
def send(data: _InvokeResponseBody, /) -> None
```

See [`pytauri.ffi.ipc.Channel.send`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-channel-send).

### send_model <Badge type="info" text="method" /> {#pytauri_wheel-lib-channel-send_model}

```python
def send_model(model: _ModelTypeVar, /) -> None
```

Equivalent to `self.send(model.model_dump_json())`.

## Commands <Badge type="info" text="class" /> {#pytauri_wheel-lib-commands}

```python
Commands(app_dir: Optional[Path] = None, *, experimental_gen_ts: bool = True)
```

**Bases:** `_PyCommands`

The commands of an app, with the plugins of its `app.toml`.

```python
from pytauri_wheel import Commands, run

commands = Commands()  # next to app.toml


@commands.command()
async def greet(body: str) -> str:
    return f"Hello, {body}!"


def main() -> int:
    return run(commands)
```

It finds `app.toml` next to the module creating it (or in `app_dir`), adds the
commands of the Python plugins enabled there (`[plugins.store]`...) and keeps the
native ones for [run](/reference/python/pytauri_wheel.lib#pytauri_wheel-lib-run). It records the types of the commands
for the TypeScript client (`pytauri-next gen-ts`).

### app_dir <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-commands-app_dir}

```python
app_dir: Path = app_dir.absolute()
```

The directory of `app.toml`, `capabilities/`, `icons/` and the built `frontend/`.

### native_plugins <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-commands-native_plugins}

```python
native_plugins: list[Plugin] = plugins(self.app_dir, self)
```

The native plugins enabled in `app.toml`, passed to the app by `run`.

### events <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-commands-events}

```python
events: dict[str, type[BaseModel]] = {}
```

The events declared with [event](/reference/python/pytauri_wheel.lib#pytauri_wheel-lib-commands-event).

### event <Badge type="info" text="method" /> {#pytauri_wheel-lib-commands-event}

```python
def event(name: str) -> Callable[[_M], _M]
```

Declare the event `name` and its payload, typed by `pytauri-next gen-ts`.

```python
@commands.event("tick")
class Tick(BaseModel):
    count: int


Emitter.emit(app_handle, "tick", Tick(count=1))
```

The frontend gets `on` from the generated `events.ts`:
`on("tick", (event) => event.payload.count)`.

## Emitter <Badge type="info" text="class" /> {#pytauri_wheel-lib-emitter}

```python
class Emitter
```

**Bases:** `_Emitter`

[tauri::Emitter](https://docs.rs/tauri/latest/tauri/trait.Emitter.html)

See also: <https://tauri.app/develop/calling-frontend/#event-system>

**Examples**

```python
from pydantic import BaseModel
from pytauri import AppHandle, Emitter


class Payload(BaseModel):  # or `RootModel`
    url: str
    num: int


def emit(app_handle: AppHandle) -> None:
    Emitter.emit(
        app_handle, "event_name", Payload(url="https://example.com", num=42)
    )
```

### emit <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri_wheel-lib-emitter-emit}

```python
def emit(slf: ImplEmitter, event: str, payload: BaseModel, /) -> None
```

Emits an event to all `targets`.

### emit_to <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri_wheel-lib-emitter-emit_to}

```python
def emit_to(slf: ImplEmitter, target: EventTargetType, event: str, payload: BaseModel, /) -> None
```

Emits an event to all `targets` matching the given target.

### emit_filter <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri_wheel-lib-emitter-emit_filter}

```python
def emit_filter(
    slf: ImplEmitter,
    event: str,
    payload: BaseModel,
    filter: Callable[[EventTargetType], bool],
    /,
) -> None
```

Emits an event to all `targets` based on the given filter.

::: warning
`filter` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


## InvokeException <Badge type="info" text="class" /> {#pytauri_wheel-lib-invokeexception}

```python
InvokeException(value: str)
```

**Bases:** `Exception`

Indicates that an exception occurred in a `command`. Similar to Rust's `Result::Err`.

When this exception is raised in a `command`,
pytauri will return it to the frontend through `Invoke.reject(value)`
and will not log the exception on the python side.

### value <Badge type="info" text="attribute" /> {#pytauri_wheel-lib-invokeexception-value}

```python
value: str = value
```

The error message that will be returned to the frontend.

## JavaScriptChannelId <Badge type="info" text="class" /> {#pytauri_wheel-lib-javascriptchannelid}

```python
class JavaScriptChannelId
```

**Bases:** `RootModel[_FFIJavaScriptChannelIdAnno]`, `Generic[_ModelTypeVar]`

This class is a wrapper around [`pytauri.ffi.ipc.JavaScriptChannelId`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-javascriptchannelid).

You can use this class as model field in pydantic model directly, or use it as model directly.

> [`pytauri.ffi.ipc.JavaScriptChannelId`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-javascriptchannelid) can't be used directly in pydantic model.

**Examples**

```py
from asyncio import Task, create_task, sleep
from typing import Any

from pydantic import BaseModel, RootModel
from pydantic.networks import HttpUrl
from pytauri import Commands
from pytauri.ipc import JavaScriptChannelId, WebviewWindow

commands = Commands()

Progress = RootModel[int]


class Download(BaseModel):
    url: HttpUrl
    channel: JavaScriptChannelId[Progress]


background_tasks: set[Task[Any]] = set()


@commands.command()
async def download(body: Download, webview_window: WebviewWindow) -> None:
    channel = body.channel.channel_on(webview_window.as_ref_webview())

    async def task():
        progress = Progress(0)
        while progress.root <= 100:
            channel.send_model(progress)
            await sleep(0.1)
            progress.root += 1

    t = create_task(task())
    background_tasks.add(t)
    t.add_done_callback(background_tasks.discard)


# Or you can use it as `body` model directly
@commands.command()
async def my_command(body: JavaScriptChannelId) -> bytes: ...
```

### from_str <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri_wheel-lib-javascriptchannelid-from_str}

```python
def from_str(value: str, /) -> Self
```

See [`pytauri.ffi.ipc.JavaScriptChannelId.from_str`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-javascriptchannelid-from_str).

### channel_on <Badge type="info" text="method" /> {#pytauri_wheel-lib-javascriptchannelid-channel_on}

```python
def channel_on(webview: Webview, /) -> Channel[_ModelTypeVar]
```

See [`pytauri.ffi.ipc.JavaScriptChannelId.channel_on`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-javascriptchannelid-channel_on).

## Listener <Badge type="info" text="class" /> {#pytauri_wheel-lib-listener}

```python
class Listener
```

[tauri::Listener](https://docs.rs/tauri/latest/tauri/trait.Listener.html)

See also: <https://tauri.app/develop/calling-rust/#event-system>

**Examples**

```python
from pydantic import BaseModel
from pytauri import AppHandle, Event, Listener


class Payload(BaseModel):  # or `RootModel`
    url: str
    num: int


def listen(app_handle: AppHandle) -> None:
    def handler(event: Event):
        assert event.id == event_id

        serialized_event = Payload.model_validate_json(event.payload)
        print(serialized_event.url, serialized_event.num)

    event_id = Listener.listen(app_handle, "event_name", handler)
```

### listen <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-listener-listen}

```python
def listen(slf: ImplListener, event: str, handler: _EventHandlerType, /) -> EventId
```

Listen to an emitted event on this manager.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### once <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-listener-once}

```python
def once(slf: ImplListener, event: str, handler: _EventHandlerType, /) -> EventId
```

Listen to an event on this manager only once.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### unlisten <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-listener-unlisten}

```python
def unlisten(slf: ImplListener, id: EventId, /) -> None
```

Remove an event listener.

### listen_any <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-listener-listen_any}

```python
def listen_any(slf: ImplListener, event: str, handler: _EventHandlerType, /) -> EventId
```

Listen to an emitted event to any target.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### once_any <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-listener-once_any}

```python
def once_any(slf: ImplListener, event: str, handler: _EventHandlerType, /) -> EventId
```

Listens once to an emitted event to any target .

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


## Manager <Badge type="info" text="class" /> {#pytauri_wheel-lib-manager}

```python
class Manager
```

[tauri::Manager](https://docs.rs/tauri/latest/tauri/trait.Manager.html)

### app_handle <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-app_handle}

```python
def app_handle(slf: ImplManager, /) -> AppHandle
```

The application handle associated with this manager.

### get_webview_window <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-get_webview_window}

```python
def get_webview_window(slf: ImplManager, label: str, /) -> Optional[WebviewWindow]
```

Fetch a single webview window from the manager.

### webview_windows <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-webview_windows}

```python
def webview_windows(slf: ImplManager, /) -> dict[str, WebviewWindow]
```

Fetch all managed webview windows.

### manage <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-manage}

```python
def manage(slf: ImplManager, state: object, /) -> bool
```

Add `state` to the state managed by the application.

If the state for the `T` type has previously been set, the state is unchanged and false is returned.
Otherwise true is returned.

### state <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-state}

```python
def state(slf: ImplManager, state_type: type[_T], /) -> _T
```

Retrieves the managed state for the type `T`.

**Raises**

- `Exception`: Panics if the state for the type `T` has not been previously [managed](/reference/python/pytauri.ffi.lib#pytauri-ffi-lib-manager).
Use [try_state](/reference/python/pytauri.ffi.lib#pytauri-ffi-lib-manager-try_state) for a non-panicking version.

### try_state <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-try_state}

```python
def try_state(slf: ImplManager, state_type: type[_T], /) -> Optional[_T]
```

Attempts to retrieve the managed state for the type `T`.

Returns `Some` if the state has previously been `managed`. Otherwise returns `None`.

### path <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri_wheel-lib-manager-path}

```python
def path(slf: ImplManager, /) -> PathResolver
```

The path resolver is a helper class for general and application-specific path APIs.

## WebviewWindow <Badge type="info" text="class" /> {#pytauri_wheel-lib-webviewwindow}

```python
class WebviewWindow
```

[tauri::webview::WebviewWindow](https://docs.rs/tauri/latest/tauri/webview/struct.WebviewWindow.html)

### run_on_main_thread <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-run_on_main_thread}

```python
def run_on_main_thread(handler: Callable[[], object], /) -> None
```

Runs the given closure on the main thread.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### label <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-label}

```python
def label() -> str
```

### on_window_event <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-on_window_event}

```python
def on_window_event(handler: Callable[[WindowEventType], None], /) -> None
```

Registers a window event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### on_webview_event <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-on_webview_event}

```python
def on_webview_event(handler: Callable[[WebviewEventType], None], /) -> None
```

Registers a window event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### on_menu_event <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-on_menu_event}

```python
def on_menu_event(handler: Callable[[Self, MenuEvent], None], /) -> None
```

Registers a global menu event listener.

::: warning
`handler` has the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run).
:::


### menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-menu}

```python
def menu() -> Optional[Menu]
```

### set_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_menu}

```python
def set_menu(menu: Menu, /) -> Optional[Menu]
```

### remove_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-remove_menu}

```python
def remove_menu() -> Optional[Menu]
```

### hide_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-hide_menu}

```python
def hide_menu() -> None
```

### show_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-show_menu}

```python
def show_menu() -> None
```

### is_menu_visible <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_menu_visible}

```python
def is_menu_visible() -> bool
```

### popup_menu <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-popup_menu}

```python
def popup_menu(menu: ImplContextMenu, /) -> None
```

### popup_menu_at <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-popup_menu_at}

```python
def popup_menu_at(menu: ImplContextMenu, position: PositionType, /) -> None
```

### scale_factor <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-scale_factor}

```python
def scale_factor() -> float
```

### inner_position <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-inner_position}

```python
def inner_position() -> _PhysicalPositionI32
```

### outer_position <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-outer_position}

```python
def outer_position() -> _PhysicalPositionI32
```

### inner_size <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-inner_size}

```python
def inner_size() -> _PhysicalSizeU32
```

### outer_size <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-outer_size}

```python
def outer_size() -> _PhysicalSizeU32
```

### is_fullscreen <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_fullscreen}

```python
def is_fullscreen() -> bool
```

### is_minimized <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_minimized}

```python
def is_minimized() -> bool
```

### is_maximized <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_maximized}

```python
def is_maximized() -> bool
```

### is_focused <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_focused}

```python
def is_focused() -> bool
```

### is_decorated <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_decorated}

```python
def is_decorated() -> bool
```

### is_resizable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_resizable}

```python
def is_resizable() -> bool
```

### is_enabled <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_enabled}

```python
def is_enabled() -> bool
```

### is_always_on_top <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_always_on_top}

```python
def is_always_on_top() -> bool
```

### is_maximizable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_maximizable}

```python
def is_maximizable() -> bool
```

### is_minimizable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_minimizable}

```python
def is_minimizable() -> bool
```

### is_closable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_closable}

```python
def is_closable() -> bool
```

### is_visible <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_visible}

```python
def is_visible() -> bool
```

### title <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-title}

```python
def title() -> str
```

### current_monitor <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-current_monitor}

```python
def current_monitor() -> Optional[Monitor]
```

### primary_monitor <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-primary_monitor}

```python
def primary_monitor() -> Optional[Monitor]
```

### monitor_from_point <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-monitor_from_point}

```python
def monitor_from_point(x: float, y: float, /) -> Optional[Monitor]
```

### available_monitors <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-available_monitors}

```python
def available_monitors() -> list[Monitor]
```

### theme <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-theme}

```python
def theme() -> Theme
```

### cursor_position <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-cursor_position}

```python
def cursor_position() -> _PhysicalPositionF64
```

### center <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-center}

```python
def center() -> None
```

### request_user_attention <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-request_user_attention}

```python
def request_user_attention(attention_type: Optional[UserAttentionType], /) -> None
```

### set_resizable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_resizable}

```python
def set_resizable(resizable: bool, /) -> None
```

### set_enabled <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_enabled}

```python
def set_enabled(enabled: bool, /) -> None
```

### set_maximizable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_maximizable}

```python
def set_maximizable(maximizable: bool, /) -> None
```

### set_minimizable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_minimizable}

```python
def set_minimizable(minimizable: bool, /) -> None
```

### set_closable <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_closable}

```python
def set_closable(closable: bool, /) -> None
```

### set_title <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_title}

```python
def set_title(title: str, /) -> None
```

### maximize <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-maximize}

```python
def maximize() -> None
```

### unmaximize <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-unmaximize}

```python
def unmaximize() -> None
```

### minimize <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-minimize}

```python
def minimize() -> None
```

### unminimize <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-unminimize}

```python
def unminimize() -> None
```

### show <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-show}

```python
def show() -> None
```

### hide <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-hide}

```python
def hide() -> None
```

### close <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-close}

```python
def close() -> None
```

### destroy <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-destroy}

```python
def destroy() -> None
```

### set_decorations <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_decorations}

```python
def set_decorations(decorations: bool, /) -> None
```

### set_shadow <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_shadow}

```python
def set_shadow(shadow: bool, /) -> None
```

### set_effects <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_effects}

```python
def set_effects(effects: Optional[Effects], /) -> None
```

### set_always_on_bottom <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_always_on_bottom}

```python
def set_always_on_bottom(always_on_bottom: bool, /) -> None
```

### set_always_on_top <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_always_on_top}

```python
def set_always_on_top(always_on_top: bool, /) -> None
```

### set_visible_on_all_workspaces <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_visible_on_all_workspaces}

```python
def set_visible_on_all_workspaces(visible_on_all_workspaces: bool, /) -> None
```

### set_content_protected <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_content_protected}

```python
def set_content_protected(protected: bool, /) -> None
```

### set_size <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_size}

```python
def set_size(size: SizeType, /) -> None
```

### set_min_size <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_min_size}

```python
def set_min_size(size: Optional[SizeType], /) -> None
```

### set_max_size <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_max_size}

```python
def set_max_size(size: Optional[SizeType], /) -> None
```

### set_position <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_position}

```python
def set_position(position: PositionType, /) -> None
```

### set_fullscreen <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_fullscreen}

```python
def set_fullscreen(fullscreen: bool, /) -> None
```

### set_focus <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_focus}

```python
def set_focus() -> None
```

### set_icon <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_icon}

```python
def set_icon(icon: Image, /) -> None
```

### set_background_color <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_background_color}

```python
def set_background_color(color: Optional[Color], /) -> None
```

### set_skip_taskbar <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_skip_taskbar}

```python
def set_skip_taskbar(skip: bool, /) -> None
```

### set_cursor_grab <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_cursor_grab}

```python
def set_cursor_grab(grab: bool, /) -> None
```

### set_cursor_visible <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_cursor_visible}

```python
def set_cursor_visible(visible: bool, /) -> None
```

### set_cursor_icon <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_cursor_icon}

```python
def set_cursor_icon(icon: CursorIcon, /) -> None
```

### set_cursor_position <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_cursor_position}

```python
def set_cursor_position(position: PositionType, /) -> None
```

### set_ignore_cursor_events <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_ignore_cursor_events}

```python
def set_ignore_cursor_events(ignore: bool, /) -> None
```

### start_dragging <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-start_dragging}

```python
def start_dragging() -> None
```

### set_overlay_icon <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_overlay_icon}

```python
def set_overlay_icon(icon: Optional[Image], /) -> None
```

### set_badge_count <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_badge_count}

```python
def set_badge_count(count: Optional[int], /) -> None
```

### set_badge_label <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_badge_label}

```python
def set_badge_label(label: Optional[str], /) -> None
```

### set_progress_bar <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_progress_bar}

```python
def set_progress_bar(progress_state: ProgressBarState, /) -> None
```

### set_title_bar_style <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_title_bar_style}

```python
def set_title_bar_style(style: TitleBarStyle, /) -> None
```

### set_theme <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_theme}

```python
def set_theme(theme: Optional[Theme], /) -> None
```

### print <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-print}

```python
def print() -> None
```

### url <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-url}

```python
def url() -> Url
```

### navigate <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-navigate}

```python
def navigate(url: Url, /) -> None
```

### reload <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-reload}

```python
def reload() -> None
```

### eval <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-eval}

```python
def eval(js: str, /) -> None
```

### open_devtools <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-open_devtools}

```python
def open_devtools() -> None
```

### close_devtools <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-close_devtools}

```python
def close_devtools() -> None
```

### is_devtools_open <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-is_devtools_open}

```python
def is_devtools_open() -> bool
```

### set_zoom <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_zoom}

```python
def set_zoom(scale_factor: float, /) -> None
```

### clear_all_browsing_data <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-clear_all_browsing_data}

```python
def clear_all_browsing_data() -> None
```

### cookies_for_url <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-cookies_for_url}

```python
def cookies_for_url(url: Url, /) -> list[Cookie]
```

### cookies <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-cookies}

```python
def cookies() -> list[Cookie]
```

### set_cookie <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-set_cookie}

```python
def set_cookie(cookie: Cookie, /) -> None
```

### delete_cookie <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-delete_cookie}

```python
def delete_cookie(cookie: Cookie, /) -> None
```

### as_ref_webview <Badge type="info" text="method" /> {#pytauri_wheel-lib-webviewwindow-as_ref_webview}

```python
def as_ref_webview() -> Webview
```

## builder_factory <Badge type="info" text="function" /> {#pytauri_wheel-lib-builder_factory}

```python
def builder_factory() -> Builder
```

A factory function for creating a [`pytauri.Builder`](/reference/python/pytauri#pytauri-builder) instance.

This is a type-hinted wrapper function for [`pytauri.builder_factory`](/reference/python/pytauri#pytauri-builder_factory).

## context_factory <Badge type="info" text="function" /> {#pytauri_wheel-lib-context_factory}

```python
def context_factory(
    src_tauri_dir: Path,
    /,
    *,
    tauri_config: Optional[_PySerdeFrom[_ConfigFrom]] = None,
) -> Context
```

Generate a `Context` based on `tauri.conf.json`, `capabilities/` and etc in the `src_tauri_dir` directory.

This type-hinted wrapper function for [`pytauri.context_factory`](/reference/python/pytauri#pytauri-context_factory).

**Parameters**

| Name | Type | Description |
|---|---|---|
| `src_tauri_dir` | `Path` | The **absolute** path of the pytauri project directory. In a typical Tauri project, it exists as the `src-tauri` directory; in the `pytauri-wheel` project, you only need to provide a similar file layout to `src-tauri`:     ```text     src-tauri/         __init__.py         tauri.conf.json         capabilities/         ...     ``` |
| `tauri_config` | Optional[_PySerdeFrom[_ConfigFrom]] | The config to be merged with `tauri.conf.json`, equivalent to the `--config` of `tauri-cli`. See: <https://tauri.app/develop/configuration-files/#extending-the-configuration>.  If `str` or `bytes` is provided, it will be deserialized into a JSON object.  ```python tauri_config = {     "build": {         "frontendDist": "http://localhost:1420",     }, }  # Or  tauri_config = json.dumps(     {         "build": {             "frontendDist": "http://localhost:1420",         },     } ) ``` |

## data_dir <Badge type="info" text="function" /> {#pytauri_wheel-lib-data_dir}

```python
def data_dir() -> Path
```

The directory for the files of the app, that only it can read on a phone.

The same in the app and in its [background tasks](/reference/python/pytauri_wheel.background), which have no
`app_handle`. It is `Manager.path(app_handle).app_data_dir()`, made if missing; on a
computer, only once the app is started.

## load_app_config <Badge type="info" text="function" /> {#pytauri_wheel-lib-load_app_config}

```python
def load_app_config(src_dir: Path, /) -> Optional[dict[str, Any]]
```

`app.toml` in `src_dir`, or `None` without one.

## plugins <Badge type="info" text="function" /> {#pytauri_wheel-lib-plugins}

```python
def plugins(src_dir: Path, commands: Optional[_PyCommands] = None, /) -> list[Plugin]
```

The plugins enabled in `app.toml`, one `[plugins.<name>]` table each.

```toml
[plugins.dialog]   # an empty table enables the plugin
[plugins.fs]
requireLiteralLeadingDot = false   # the plugin's own config
[plugins.store]    # a Python plugin
```

Built-in plugins are returned, for `builder.build(plugins=...)`; their
`<name>:default` permissions are granted to every window (see
[`pytauri_wheel.lib.context_factory`](/reference/python/pytauri_wheel.lib#pytauri_wheel-lib-context_factory)). Python plugins (packages declaring a
`pytauri_next.plugins` entry point, like `store` and `sql`) are created with the
table as keyword arguments and installed into `commands`: call this where
`commands` is created, so that hot reload and `pytauri-next gen-ts` see them.

## run <Badge type="info" text="function" /> {#pytauri_wheel-lib-run}

```python
def run(
    commands: Commands,
    /,
    *,
    background: Sequence[Background] = (),
    setup: Optional[Callable[[AppHandle], Any]] = None,
    lifespan: Optional[Callable[[AppHandle], AbstractAsyncContextManager[Any]]] = None,
    shutdown_timeout: float = 5,
) -> int
```

Run the app until its last window closes; returns its exit code.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `commands` | `Commands` | the app's commands. |
| `background` | Sequence[Background] | async functions started with the app (`await task(app_handle)`), on the event loop of the commands: tickers, a FastAPI/uvicorn server... They are cancelled when the app exits, then awaited for up to `shutdown_timeout` seconds. |
| `setup` | Optional[Callable[[AppHandle], Any]] | called with the app handle when the app starts, its windows created (`Manager.get_webview_window(app_handle, "main")`): tray icon, menus... An async `setup` is started on the event loop, not awaited. |
| `lifespan` | Optional[Callable[[AppHandle], AbstractAsyncContextManager[Any]]] | an async context manager (`@asynccontextmanager`), entered on the event loop before the app starts (before any command and background task) and exited when it closes, after the background tasks: open and close resources there (a database, an HTTP client). An error on entering it is raised by `run()`; the app does not start. |
| `shutdown_timeout` | `float` | seconds to wait for the background tasks, the commands still running and the end of `lifespan`. |

On exit, the commands still running and the background tasks are cancelled, and
awaited while the app still runs: a command answering the frontend needs the app's
event loop (on macOS, WebKit waits for the main thread).

## sidecar_path <Badge type="info" text="function" /> {#pytauri_wheel-lib-sidecar_path}

```python
def sidecar_path(name: str) -> Path
```

Where the sidecar `name` (a `bundle.externalBin` entry) is installed.

Next to the app's executable, in a bundle and under `pytauri-next dev` alike:
`subprocess.run([sidecar_path("ffmpeg"), ...])`. Same file as the frontend's
`Command.sidecar("binaries/ffmpeg")`.
