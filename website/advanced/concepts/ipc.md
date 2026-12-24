# IPC

## Calling Python from the Frontend

Ref:

- [`pytauri.ipc.Commands`](/reference/python/pytauri.ipc#pytauri-ipc-commands)
- [Calling Python from the Frontend](../../guide/commands.md): the task-oriented guide
- <https://tauri.app/develop/calling-rust/>: the commands of the Rust `tauri` crate, which this API mirrors

The Python IPC API follows the command model of the Rust `tauri` crate, so its documentation applies to PyTauri Next as well.

### Commands

#### Registering Commands

You can register a command handler using the decorator [@Commands.command](/reference/python/pytauri.ipc#pytauri-ipc-commands-command).

Similar to `tauri::command!`, the `handler` signature can be arbitrary. We will use `inspect.signature` to inspect its signature and dynamically pass the required parameters.

::: info
You might have seen this pattern in `FastAPI`🤓.
:::

The currently supported signature pattern is [ArgumentsType](/reference/python/pytauri.ipc#pytauri-ipc-argumentstype). You must ensure that the parameter names and type annotations are correct, and `@Commands.command` will check them.

```python
# pyright: reportRedeclaration=none
# ruff: noqa: F811

from pytauri import AppHandle, Commands

commands = Commands()


# ⭐ OK
@commands.command()
async def command(body: bytes) -> bytes: ...


# ⭐ OK
@commands.command()
async def command(body: bytes, app_handle: AppHandle) -> bytes: ...


# 💥 ERROR: missing/wrong type annotation
@commands.command()
async def command(
    body: bytes,
    app_handle,  # pyright: ignore[reportUnknownParameterType, reportMissingParameterType]  # noqa: ANN001
) -> bytes: ...


# 💥 ERROR: wrong parameter name
@commands.command()
async def command(body: bytes, foo: AppHandle) -> bytes: ...


# 💥 ERROR: not an async function
@commands.command()  # pyright: ignore[reportArgumentType, reportUntypedFunctionDecorator]
def command(body: bytes) -> bytes: ...
```

#### Deserializing the Body using `BaseModel`

For the `body` argument, it is of type `bytes`, allowing you to pass binary data such as files between the frontend and backend.

However, in most cases, we want strong type checking when calling. Rust `tauri` achieves this through `serde`, while `pytauri` uses [pydantic](https://github.com/pydantic/pydantic).

::: info
`pydantic` is a super-fast Python validation and serialization library written in `rust`/`pyo3` 🤓.
:::

If you use BaseModel/RootModel as the type annotation for the `body` parameter/return value, pytauri will automatically serialize/deserialize it for you:

```python
# pyright: reportRedeclaration=none
# ruff: noqa: F811

from pydantic import BaseModel, RootModel
from pytauri import AppHandle, Commands

commands = Commands()


class Input(BaseModel):
    foo: str
    bar: int


Output = RootModel[list[str]]


# ⭐ OK
@commands.command()
async def command(body: Input, app_handle: AppHandle) -> Output: ...


# ⭐ OK
@commands.command()
async def command(body: Input) -> bytes: ...


# ⭐ OK
@commands.command()
async def command(body: bytes) -> Output: ...
```

#### Deserializing the Body using arbitrary types

::: info
This is an experimental feature. If we find that it causes more problems than benefits, it may be removed in the future. You may also encounter some bugs—please report them on GitHub issues!
:::

For types like `str`, it would be cumbersome to explicitly declare `StrModel = RootModel[str]` every time. Since pytauri `v0.7`, if you use types other than `bytes`/`BaseModel`/`RootModel` as the type annotation for the `body` parameter or return value, pytauri will automatically convert them to BaseModel/TypeAdapter behind the scenes.

```python
# pyright: reportRedeclaration=none
# ruff: noqa: F811

from datetime import datetime
from typing import Optional, Union

from pydantic import RootModel
from pytauri import AppHandle, Commands

commands = Commands()

StrModel = RootModel[str]


# ⭐ OK
@commands.command()
async def command(body: datetime, app_handle: AppHandle) -> None: ...


# ⭐ OK
@commands.command()
async def command(body: Union[str, int]) -> bytes: ...


# ⭐ OK
@commands.command()
async def command(body: Optional[str]) -> StrModel: ...


# ⭐ OK
@commands.command()
async def command() -> bool: ...
```

::: details Implementation details
These are the current implementation details (which may change in the future). This means you need to pay attention to the lru_cache cache missing issue:

```python
from functools import cache
from typing import Any, Optional, cast

from pydantic import BaseModel, RootModel

__all__ = ["to_model"]


def to_model(type_: Any) -> Optional[type[RootModel[Any]]]:
    if type_ is bytes:
        return
    if isinstance(type_, type) and issubclass(type_, BaseModel):
        return

    type_ = cast(Any, type_)  # make pyright happy
    return _to_model_cache(type_)


@cache
def _to_model_cache(type_: Any) -> type[RootModel[Any]]:
    return RootModel[type_]
```
:::

#### Generate Invoke Handler for App

To execute async commands, we need an async runtime. We use `anyio.from_thread.BlockingPortal` as the async runtime in a child thread (the main thread runs the app's window event loop).

Refer to the [anyio docs](https://anyio.readthedocs.io/en/stable/threads.html#calling-asynchronous-code-from-an-external-thread) for more information.

You can obtain a `BlockingPortal` as follows:

- `anyio.from_thread.start_blocking_portal`
- `anyio.from_thread.BlockingPortalProvider`

After that, you generate an `invoke_handler` and pass it to the `App`, similar to Rust's `tauri::generate_handler`.
Projects created by `pytauri-next new` already do this in `main()` (see [Project Structure](../../guide/project-structure.md)):

```python
from anyio.from_thread import start_blocking_portal
from pytauri import Commands, builder_factory, context_factory

commands = Commands()


with start_blocking_portal("asyncio") as portal:  # or "trio"
    builder = builder_factory()
    app = builder.build(
        context_factory(),
        invoke_handler=commands.generate_handler(portal),
    )
    exit_code = app.run_return()
```

The key point here is that **you must not close the `BlockingPortal` (i.e., do not exit the context manager) while [App.run](/reference/python/pytauri#pytauri-app-run) is still running**.

If you want to obtain this `invoke_handler` and keep the `BlockingPortal` running, you can use `contextlib.ExitStack` to achieve this:

```python
from contextlib import ExitStack
from sys import exc_info

from anyio.from_thread import start_blocking_portal
from pytauri import Commands

commands = Commands()

exit_stack = ExitStack()
portal = exit_stack.enter_context(start_blocking_portal("asyncio"))


# 👉 the `invoke_handler` will keep available until the `ExitStack` is closed
invoke_handler = commands.generate_handler(portal)

"""do some stuff ..."""

# 👉 then remember to close the `ExitStack` to exit the portal
exit_stack.__exit__(*exc_info())
```

You can also spawn tasks in the async runtime (in the child thread) from the main thread in a thread-safe manner using the `portal`: <https://anyio.readthedocs.io/en/stable/threads.html#spawning-tasks-from-worker-threads>

#### Calling Commands

`pyInvoke` comes from the npm package `tauri-plugin-pytauri-next-api`. The frontend needs the `"pytauri-next:default"` permission in its capabilities (already granted in projects created by `pytauri-next new`).

```typescript
import { pyInvoke } from "tauri-plugin-pytauri-next-api";
// or if tauri config `app.withGlobalTauri = true`:
//
// ```js
// const { pyInvoke } = window.__TAURI__.pytauri;
// ```

const output = await pyInvoke<string>("command", { foo: "foo", bar: 42 });
```

When the command returns `bytes`, `pyInvokeBinary` (same package, same arguments) resolves
to a `Uint8Array` and rejects with a `TypeError` for any other answer:

```typescript
import { pyInvokeBinary } from "tauri-plugin-pytauri-next-api";

const data = await pyInvokeBinary("binary_command");
```

`pyInvoke` takes the same arguments as `invoke` from `@tauri-apps/api/core`:

- <https://tauri.app/develop/calling-rust/#basic-example>
- <https://tauri.app/reference/javascript/api/namespacecore/#invoke>

#### Returning Errors to the Frontend

Similar to `FastAPI`, as long as you throw an [InvokeException](/reference/python/pytauri.ipc#pytauri-ipc-invokeexception) in the `command`, the promise will reject with the error message.

```python
from pytauri import Commands
from pytauri.ipc import InvokeException

commands = Commands()


@commands.command()
async def command() -> None:
    raise InvokeException("error message")
```

#### Accessing Request Headers

ref: <https://tauri.app/develop/calling-rust/#accessing-raw-request>

When passing binary data, you may find it useful to send and access custom request headers:

```python
from pytauri import Commands
from pytauri.ipc import Headers

commands = Commands()


@commands.command()
async def command(body: bytes, headers: Headers) -> None:  # noqa: ARG001
    print(headers)
```

```typescript
import { pyInvoke } from "tauri-plugin-pytauri-next-api";

const buffer = new ArrayBuffer(16);
const output = await pyInvoke<null>("command", buffer, {
  headers: {
    foo: "bar"
  }
});
```

## Calling Frontend from Python

Ref:

- [Calling the Frontend from Python](../../guide/events-channels.md): the task-oriented guide
- <https://tauri.app/develop/calling-frontend/>
- [`pytauri.ipc.JavaScriptChannelId`](/reference/python/pytauri.ipc#pytauri-ipc-javascriptchannelid) and [`pytauri.ipc.Channel`](/reference/python/pytauri.ipc#pytauri-ipc-channel)
- [`pytauri.webview.WebviewWindow.eval`](/reference/python/pytauri.webview#pytauri-webview-webviewwindow-eval)

### Channels

> Channels are designed to be fast and deliver ordered data. They are used internally for streaming operations such as download progress, child process output, and WebSocket messages.

To use a `channel`, you only need to add the [JavaScriptChannelId](/reference/python/pytauri.ipc#pytauri-ipc-javascriptchannelid) field to the `BaseModel`/`RootModel`, and then use [JavaScriptChannelId.channel_on](/reference/python/pytauri.ipc#pytauri-ipc-javascriptchannelid-channel_on) to get a [Channel](/reference/python/pytauri.ipc#pytauri-ipc-channel) instance.

::: info
`JavaScriptChannelId` itself is a `RootModel`, so you can directly use it as the `body` parameter.
:::

```python
from pydantic import RootModel
from pytauri import Commands
from pytauri.ipc import Channel, JavaScriptChannelId
from pytauri.webview import WebviewWindow

commands = Commands()

Msg = RootModel[str]


@commands.command()
async def command(
    body: JavaScriptChannelId[Msg], webview_window: WebviewWindow
) -> None:
    channel: Channel[Msg] = body.channel_on(webview_window.as_ref_webview())

    # 👇 you should do this as background task, here just keep it simple as a example
    channel.send_model(Msg("message"))
```

```typescript
import { pyInvoke } from "tauri-plugin-pytauri-next-api";
import { Channel } from "@tauri-apps/api/core";
// const { pyInvoke } = window.__TAURI__.pytauri;
// const { Channel } = window.__TAURI__.core;

const channel = new Channel<string>((msg) => console.log(msg));

await pyInvoke("command", channel);
```

### Evaluating JavaScript

You can use [WebviewWindow.eval](/reference/python/pytauri.webview#pytauri-webview-webviewwindow-eval) to evaluate JavaScript code in the frontend.

## Event System

Ref:

- <https://tauri.app/develop/calling-frontend/#event-system>
- <https://tauri.app/develop/calling-rust/#event-system>
- [`pytauri.Listener`](/reference/python/pytauri#pytauri-listener)
- [`pytauri.Emitter`](/reference/python/pytauri#pytauri-emitter)

The event system provides bi-directional communication between the backend (Python or Rust) and your frontend.

It is designed for situations where small amounts of data need to be streamed, or where you need a multi-consumer multi-producer pattern (e.g. a push notification system).

It is not designed for low latency or high throughput: use [channels](#channels) to stream data.

Compared to commands, events have no strong type support, their payloads are always JSON strings (unsuitable for big messages), and the capabilities system cannot restrict them.

See:

- [`pytauri.Listener--examples`](/reference/python/pytauri#pytauri-listener--examples)
- [`pytauri.Emitter--examples`](/reference/python/pytauri#pytauri-emitter--examples)

