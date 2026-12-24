# Commands

Frontend code calls Python **commands** with `pyInvoke()`. A command is an `async def`
(or plain `def`) function registered on a `Commands` object.

## Your first command

```python [src-python/my_app/__init__.py]
from pytauri import Commands

commands = Commands()


@commands.command()
async def hello() -> str:
    return "Hello from Python"
```

```ts [src/main.ts]
import { pyInvoke } from "pytauri-next";

const message = await pyInvoke<string>("hello");
```

The command name is the function name. Pass another one with
`@commands.command("other_name")`.

::: info
`pyInvoke` needs the `"pytauri-next:default"` permission in
`capabilities/default.toml` (already there in new projects).
:::

## Arguments

A command receives the frontend payload in its `body` parameter. Annotate it with a
[Pydantic](https://docs.pydantic.dev) model to get validation and typing for free:

```python
from pydantic import BaseModel


class Person(BaseModel):
    name: str
    age: int = 0


@commands.command()
async def greet(body: Person) -> str:
    return f"Hello, {body.name} ({body.age})!"
```

```ts
await pyInvoke<string>("greet", { name: "Ada", age: 36 });
```

For a single value, use a `RootModel`, or annotate `body: bytes` to get the raw payload.

```python
from pydantic import RootModel

Number = RootModel[int]


@commands.command()
async def double(body: Number) -> int:
    return body.root * 2
```

## Return values

Return anything Pydantic can serialize: `str`, `int`, `list`, `dict`, a `BaseModel`...
Return `bytes` to send binary data, received as an `ArrayBuffer` in JS. `bytearray` and
`memoryview` are not accepted as return types: convert them with `bytes(data)`.

For a binary answer, `pyInvokeBinary()` gives a `Uint8Array` directly, and throws a
`TypeError` if the command did not answer with bytes:

```python
from array import array


@commands.command()
def waveform() -> bytes:
    return array("f", [0.0, 0.5, 1.0]).tobytes()  # 32-bit floats
```

```ts
import { pyInvokeBinary } from "pytauri-next";

const bytes = await pyInvokeBinary("waveform"); // Uint8Array
const samples = new Float32Array(bytes.buffer);
```

It takes the same arguments as `pyInvoke()`.

A call costs about half a millisecond, most of it in the web view's IPC: prefer one call
doing more work to many small ones. For large data, `bytes` in and out is about twice as
fast as JSON; to stream (progress, chunks), use a channel (see
[the IPC benchmark](https://github.com/tsiresymila1/pytauri/tree/main/benchmarks/ipc)).

## Injected arguments

Besides `body`, a command can ask for these parameters **by name**:

| Parameter | Type | What |
|---|---|---|
| `app_handle` | `pytauri.AppHandle` | the app: windows, paths, events, state |
| `webview_window` | `pytauri.webview.WebviewWindow` | the window that called |
| `headers` | `pytauri.ipc.Headers` | the request headers |
| any name | `Annotated[T, State()]` | a [managed state](state.md) |

```python
from pytauri import AppHandle, Manager


@commands.command()
async def data_dir(app_handle: AppHandle) -> str:
    return str(Manager.path(app_handle).app_data_dir())
```

## Errors

Raise `InvokeException` to reject the JS promise with a message:

```python
from pytauri.ipc import InvokeException


@commands.command()
async def divide(body: Pair) -> float:
    if body.b == 0:
        raise InvokeException("division by zero")
    return body.a / body.b
```

```ts
try {
  await pyInvoke("divide", { a: 1, b: 0 });
} catch (e) {
  console.error(e); // "division by zero"
}
```

Any other exception also rejects the promise, and is logged on the Python side.
Validation errors of `body` are returned to the frontend as well.

## Sync and blocking code

Commands run on the app's asyncio event loop. A plain `def` command is supported and is
run in a worker thread, so it may block:

```python
@commands.command()
def checksum(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()
```

In an `async def` command, run blocking work with `anyio.to_thread.run_sync(...)`.
See [Concepts: async](../advanced/concepts/async.md).

## Typed client

Generate TypeScript types and a typed client from your Pydantic models: see
[Generate TypeScript client](../advanced/rust/gen-ts.md).

