---
outline: [2, 3]
---

# pytauri.ipc

[tauri::ipc](https://docs.rs/tauri/latest/tauri/ipc/index.html)

## ArgumentsType <Badge type="info" text="class" /> {#pytauri-ipc-argumentstype}

```python
class ArgumentsType
```

**Bases:** `_BaseArgumentsType`

The bound arguments of a command.

Each key is optional, depending on the keys of the bound [ResolvedArgumentsType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-resolvedargumentstype).

You can use it like `**kwargs`, for example `command(**arguments)`.

## Channel <Badge type="info" text="class" /> {#pytauri-ipc-channel}

```python
Channel(ffi_channel: _FFIChannel, /)
```

**Bases:** `Generic[_ModelTypeVar]`

This class is a wrapper around [`pytauri.ffi.ipc.Channel`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-channel).

It adds the following methods:

- [send_model](/reference/python/pytauri.ipc#pytauri-ipc-channel-send_model)

**Examples**

See [JavaScriptChannelId][pytauri.ipc.JavaScriptChannelId--examples]

### id <Badge type="info" text="method" /> {#pytauri-ipc-channel-id}

```python
def id() -> int
```

See [`pytauri.ffi.ipc.Channel.id`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-channel-id).

### send <Badge type="info" text="method" /> {#pytauri-ipc-channel-send}

```python
def send(data: _InvokeResponseBody, /) -> None
```

See [`pytauri.ffi.ipc.Channel.send`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-channel-send).

### send_model <Badge type="info" text="method" /> {#pytauri-ipc-channel-send_model}

```python
def send_model(model: _ModelTypeVar, /) -> None
```

Equivalent to `self.send(model.model_dump_json())`.

## Commands <Badge type="info" text="class" /> {#pytauri-ipc-commands}

```python
Commands(*, experimental_gen_ts: bool = False)
```

**Bases:** `UserDict[str, _PyInvokHandleData]`

This class provides features similar to [tauri::generate_handler](https://docs.rs/tauri/latest/tauri/macro.generate_handler.html).

Typically, you would use [Commands.command](/reference/python/pytauri#pytauri-commands-command) to register a command handler function.
Then, use [Commands.generate_handler](/reference/python/pytauri#pytauri-commands-generate_handler) to get an `invoke_handler`
for use with [BuilderArgs](/reference/python/pytauri#pytauri-builderargs).

### generate_handler <Badge type="info" text="method" /> {#pytauri-ipc-commands-generate_handler}

```python
def generate_handler(portal: BlockingPortal, /) -> _InvokeHandlerProto
```

This method is similar to [tauri::generate_handler](https://docs.rs/tauri/latest/tauri/macro.generate_handler.html).

You can use this method to get `invoke_handler` for use with [BuilderArgs](/reference/python/pytauri#pytauri-builderargs).

**Examples**

```py
from anyio.from_thread import start_blocking_portal

commands = Commands()

with start_blocking_portal(backend) as portal:
    invoke_handler = commands.generate_handler(portal)
    ...
```

::: warning
The `portal` must remain valid while the returned `invoke_handler` is being used.
:::


### wrap_pyfunc <Badge type="info" text="method" /> {#pytauri-ipc-commands-wrap_pyfunc}

```python
def wrap_pyfunc(pyfunc: _WrappablePyHandlerType, *, _gen_ts_cmd: Optional[str] = None) -> _PyHandlerType
```

Wrap a `Callable` to conform to the definition of PyHandlerType.

Specifically:

- If `pyfunc` has a `KEYWORD_ONLY` parameter named `body`:
    - If `body` is `bytes`:
        do nothing.
    - If `issubclass(body, BaseModel)`:
        wrap this callable as a new function with a `body: bytes` parameter.
    - Otherwise:
        try to convert it to a `BaseModel`/`TypeAdapter`, and proceed as in the `BaseModel` branch.
- Handle the return type:
    - If the return type is `bytes`:
        do nothing.
    - If `issubclass(return_type, BaseModel)`:
        wrap this callable as a new function with `return: str` value.
    - Otherwise:
        try to convert it to a `BaseModel`/`TypeAdapter`, and proceed as in the `BaseModel` branch.
- If `pyfunc` is a sync (`def`) function, it will be run in a worker thread
    via `anyio.to_thread.run_sync`, so it won't block the event loop.
    NOTE: this is not suitable for CPU-bound tasks because of the GIL.
- If no wrapping is needed, the original `pyfunc` will be returned.

The `pyfunc` will be decorated using `functools.wraps`, and its `__signature__` will also be updated.

### parse_parameters <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ipc-commands-parse_parameters}

```python
def parse_parameters(pyfunc: _PyHandlerType, /) -> ParametersType
```

Check the signature of a `Callable` and return the parameters.

Check if the Signature of `pyfunc` conforms to [ArgumentsType](/reference/python/pytauri.ipc#pytauri-ipc-argumentstype),
and if the return value is [bytes][] or [str][].

**Parameters**

| Name | Type | Description |
|---|---|---|
| `pyfunc` | `_PyHandlerType` | The `Callable` to check. |

**Returns**

- `ParametersType` — The parameters of the `pyfunc`. You can use it with [Invoke.bind_to](/reference/python/pytauri.ipc#pytauri-ipc-invoke-bind_to).

**Raises**

- `ValueError`: If the signature does not conform to the expected pattern.

### set_command <Badge type="info" text="method" /> {#pytauri-ipc-commands-set_command}

```python
def set_command(command: str, handler: _WrappablePyHandlerType, /) -> None
```

Set a command handler.

This method internally calls [parse_parameters](/reference/python/pytauri#pytauri-commands-parse_parameters)
and [wrap_pyfunc](/reference/python/pytauri#pytauri-commands-wrap_pyfunc), `parse_parameters(wrap_pyfunc(handler))`.

### command <Badge type="info" text="method" /> {#pytauri-ipc-commands-command}

```python
def command(command: Optional[str] = None, /) -> _RegisterType[_WrappablePyHandlerTypeVar]
```

A [decorator](https://docs.python.org/3/glossary.html#term-decorator) to register a command handler.

**Examples**

```py
commands = Commands()


@commands.command()
async def my_command(body: FooModel, app_handle: AppHandle) -> BarModel: ...


@commands.command("foo_command")
async def my_command2(
    body: FooModel, app_handle: AppHandle
) -> BarModel: ...
```

This method internally calls [set_command](/reference/python/pytauri#pytauri-commands-set_command),
which means the function signature must conform to [ArgumentsType](/reference/python/pytauri.ipc#pytauri-ipc-argumentstype).

**Parameters**

| Name | Type | Description |
|---|---|---|
| `command` | Optional[str] | The name of the command. If not provided, the `__name__` of `callable` will be used. |

**Raises**

- `ValueError`: If a command with the same name already exists.
If it's expected, use [set_command](/reference/python/pytauri#pytauri-commands-set_command) instead.

### experimental_gen_ts <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri-ipc-commands-experimental_gen_ts}

```python
async def experimental_gen_ts(
    output_dir: Union[str, PathLike[str]],
    json2ts_cmd: str,
    *,
    cmd_alias: Optional[Callable[[str], str]] = to_camel,
) -> None
```

Generate TypeScript types and API client from the registered commands.

This method is only available if `experimental_gen_ts` is set to `True`
when creating the `Commands` instance.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `output_dir` | Union[str, PathLike[str]] | The directory to output the generated TypeScript files. |
| `json2ts_cmd` | `str` | The command to run [json-schema-to-typescript] to generate TypeScript types. [json-schema-to-typescript]: https://github.com/bcherny/json-schema-to-typescript/ |
| `cmd_alias` | Optional[Callable[[str], str]] | An optional function to convert command names to TypeScript style. By default, it uses to_camel. |

**Raises**

- `RuntimeError`: If `experimental_gen_ts` is not enabled when creating the `Commands`
instance.

### experimental_gen_ts_background <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri-ipc-commands-experimental_gen_ts_background}

```python
async def experimental_gen_ts_background(
    output_dir: Union[str, PathLike[str]],
    json2ts_cmd: str,
    *,
    cmd_alias: Optional[Callable[[str], str]] = to_camel,
) -> None
```

Generate TypeScript types and API client from the registered commands in the background.

See [experimental_gen_ts](/reference/python/pytauri.ipc#pytauri-ipc-commands-experimental_gen_ts) for more details.
This method is equivalent to:

```python
try:
    await self.experimental_gen_ts(
        output_dir,
        json2ts_cmd,
        cmd_alias=cmd_alias,
    )
except Exception:
    logging.exception(...)
    return None
```

## Headers <Badge type="info" text="attribute" /> {#pytauri-ipc-headers}

```python
Headers = TypeAliasType('Headers', list[tuple[bytes, bytes]])
```

[http::header::HeaderMap::iter](https://docs.rs/http/latest/http/header/struct.HeaderMap.html#method.iter)

`(key, value)` pairs of headers.

> Each key will be yielded once per associated value.
> So, if a key has 3 associated values, it will be yielded 3 times.

```python
[(b"key0", b"value00"), (b"key0", b"value01"), (b"key1", b"value1")]
```

::: tip
You can use libraries like [multidict][] or [httpx.Headers] to convert it into dict
for more efficient retrieval of a specific header.

[httpx.Headers]: https://www.python-httpx.org/api/#headers
:::


## Invoke <Badge type="info" text="class" /> {#pytauri-ipc-invoke}

```python
class Invoke
```

[tauri::ipc::Invoke](https://docs.rs/tauri/latest/tauri/ipc/struct.Invoke.html)

### command <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ipc-invoke-command}

```python
command: str
```

The name of the current command.

### webview_label <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ipc-invoke-webview_label}

```python
webview_label: str
```

The label of the webview that sent this call (pytauri-next-core >= 0.9.5).

### bind_to <Badge type="info" text="method" /> {#pytauri-ipc-invoke-bind_to}

```python
def bind_to(parameters: ParametersType) -> Optional[InvokeResolver[_ArgumentsTypeVar]]
```

Consumes this `Invoke` and binds parameters.

If the frontend illegally calls the IPC,
this method will automatically reject this `Invoke` and return `None`.

The return value [InvokeResolver.arguments](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-invokeresolver-arguments)
is not the same object as the input `parameters`.

### resolve <Badge type="info" text="method" /> {#pytauri-ipc-invoke-resolve}

```python
def resolve(value: _InvokeResponseBody) -> None
```

Consumes this `Invoke` and resolves the command with the given value.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `value` | `_InvokeResponseBody` | The value to resolve the command with.  - If `str`, it will be serialized as JSON on the frontend. - If `bytes`, it will be sent as `ArrayBuffer` to the frontend. |

### reject <Badge type="info" text="method" /> {#pytauri-ipc-invoke-reject}

```python
def reject(value: str) -> None
```

Consumes this `Invoke` and rejects the command with the given value.

## InvokeException <Badge type="info" text="class" /> {#pytauri-ipc-invokeexception}

```python
InvokeException(value: str)
```

**Bases:** `Exception`

Indicates that an exception occurred in a `command`. Similar to Rust's `Result::Err`.

When this exception is raised in a `command`,
pytauri will return it to the frontend through `Invoke.reject(value)`
and will not log the exception on the python side.

### value <Badge type="info" text="attribute" /> {#pytauri-ipc-invokeexception-value}

```python
value: str = value
```

The error message that will be returned to the frontend.

## InvokeResolver <Badge type="info" text="class" /> {#pytauri-ipc-invokeresolver}

```python
class InvokeResolver
```

**Bases:** `Generic[_ArgumentsTypeVar]`

[tauri::ipc::InvokeResolver](https://docs.rs/tauri/latest/tauri/ipc/struct.InvokeResolver.html)

### arguments <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ipc-invokeresolver-arguments}

```python
arguments: _ArgumentsTypeVar
```

The bound arguments of the current command.

### resolve <Badge type="info" text="method" /> {#pytauri-ipc-invokeresolver-resolve}

```python
def resolve(value: _InvokeResponseBody) -> None
```

Consumes this `InvokeResolver` and resolves the command with the given value.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `value` | `_InvokeResponseBody` | The value to resolve the command with.  - If `str`, it will be serialized as JSON on the frontend. - If `bytes`, it will be sent as `ArrayBuffer` to the frontend. |

### reject <Badge type="info" text="method" /> {#pytauri-ipc-invokeresolver-reject}

```python
def reject(value: str) -> None
```

Consumes this `InvokeResolver` and rejects the command with the given value.

## JavaScriptChannelId <Badge type="info" text="class" /> {#pytauri-ipc-javascriptchannelid}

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

### from_str <Badge type="info" text="method" /> <Badge type="info" text="classmethod" /> {#pytauri-ipc-javascriptchannelid-from_str}

```python
def from_str(value: str, /) -> Self
```

See [`pytauri.ffi.ipc.JavaScriptChannelId.from_str`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-javascriptchannelid-from_str).

### channel_on <Badge type="info" text="method" /> {#pytauri-ipc-javascriptchannelid-channel_on}

```python
def channel_on(webview: Webview, /) -> Channel[_ModelTypeVar]
```

See [`pytauri.ffi.ipc.JavaScriptChannelId.channel_on`](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-javascriptchannelid-channel_on).

## ParametersType <Badge type="info" text="class" /> {#pytauri-ipc-parameterstype}

```python
class ParametersType
```

**Bases:** `TypedDict`

The parameters of a command.

You can use this with [Invoke.bind_to](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-invoke-bind_to).
All keys are optional. If a key exists, it will be assigned a value corresponding to
[ResolvedArgumentsType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-resolvedargumentstype).

### body <Badge type="info" text="attribute" /> {#pytauri-ipc-parameterstype-body}

```python
body: Any
```

Whatever. We just use the `key`, not the `value`.

### app_handle <Badge type="info" text="attribute" /> {#pytauri-ipc-parameterstype-app_handle}

```python
app_handle: Any
```

Whatever. We just use the `key`, not the `value`.

### webview_window <Badge type="info" text="attribute" /> {#pytauri-ipc-parameterstype-webview_window}

```python
webview_window: Any
```

Whatever. We just use the `key`, not the `value`.

### headers <Badge type="info" text="attribute" /> {#pytauri-ipc-parameterstype-headers}

```python
headers: Any
```

Whatever. We just use the `key`, not the `value`.

### states <Badge type="info" text="attribute" /> {#pytauri-ipc-parameterstype-states}

```python
states: dict[str, type[Any]]
```

A dictionary of state classes.

## ResolvedArgumentsType <Badge type="info" text="class" /> {#pytauri-ipc-resolvedargumentstype}

```python
class ResolvedArgumentsType
```

**Bases:** `_BaseArgumentsType`

The resolved arguments of a invoked command.

It contains the resolved values of the parameters in [ParametersType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-parameterstype).

### states <Badge type="info" text="attribute" /> {#pytauri-ipc-resolvedargumentstype-states}

```python
states: dict[str, Annotated[Any, State()]]
```

The value is an instance of the state class in [ParametersType.states](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-parameterstype-states).

## State <Badge type="info" text="class" /> {#pytauri-ipc-state}

```python
class State
```

A marker for state in [ArgumentsType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-argumentstype).

**Examples**

```python
from typing import Annotated

from pytauri import Commands, State

commands = Commands()


class MyState:
    foo: int


@commands.command()
async def command(state: Annotated[MyState, State()]) -> int:
    return state.foo
```
