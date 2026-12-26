---
outline: [2, 3]
---

# pytauri.ffi.ipc

[tauri::ipc](https://docs.rs/tauri/latest/tauri/ipc/index.html)

## ArgumentsType <Badge type="info" text="class" /> {#pytauri-ffi-ipc-argumentstype}

```python
class ArgumentsType
```

**Bases:** `_BaseArgumentsType`

The bound arguments of a command.

Each key is optional, depending on the keys of the bound [ResolvedArgumentsType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-resolvedargumentstype).

You can use it like `**kwargs`, for example `command(**arguments)`.

## Channel <Badge type="info" text="class" /> {#pytauri-ffi-ipc-channel}

```python
class Channel
```

[tauri::ipc::Channel](https://docs.rs/tauri/latest/tauri/ipc/struct.Channel.html)

### id <Badge type="info" text="method" /> {#pytauri-ffi-ipc-channel-id}

```python
def id() -> int
```

The channel identifier.

### send <Badge type="info" text="method" /> {#pytauri-ffi-ipc-channel-send}

```python
def send(data: _InvokeResponseBody, /) -> None
```

Sends the given data through the channel.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `data` | `_InvokeResponseBody` | The data to send.  - If `str`, it will be deserialized as JSON on the frontend. - If `bytes`, it will be sent as `ArrayBuffer` to the frontend. |

## Headers <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-headers}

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


## Invoke <Badge type="info" text="class" /> {#pytauri-ffi-ipc-invoke}

```python
class Invoke
```

[tauri::ipc::Invoke](https://docs.rs/tauri/latest/tauri/ipc/struct.Invoke.html)

### command <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-ipc-invoke-command}

```python
command: str
```

The name of the current command.

### webview_label <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-ipc-invoke-webview_label}

```python
webview_label: str
```

The label of the webview that sent this call (pytauri-next-core >= 0.9.5).

### bind_to <Badge type="info" text="method" /> {#pytauri-ffi-ipc-invoke-bind_to}

```python
def bind_to(parameters: ParametersType) -> Optional[InvokeResolver[_ArgumentsTypeVar]]
```

Consumes this `Invoke` and binds parameters.

If the frontend illegally calls the IPC,
this method will automatically reject this `Invoke` and return `None`.

The return value [InvokeResolver.arguments](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-invokeresolver-arguments)
is not the same object as the input `parameters`.

### resolve <Badge type="info" text="method" /> {#pytauri-ffi-ipc-invoke-resolve}

```python
def resolve(value: _InvokeResponseBody) -> None
```

Consumes this `Invoke` and resolves the command with the given value.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `value` | `_InvokeResponseBody` | The value to resolve the command with.  - If `str`, it will be serialized as JSON on the frontend. - If `bytes`, it will be sent as `ArrayBuffer` to the frontend. |

### reject <Badge type="info" text="method" /> {#pytauri-ffi-ipc-invoke-reject}

```python
def reject(value: str) -> None
```

Consumes this `Invoke` and rejects the command with the given value.

## InvokeResolver <Badge type="info" text="class" /> {#pytauri-ffi-ipc-invokeresolver}

```python
class InvokeResolver
```

**Bases:** `Generic[_ArgumentsTypeVar]`

[tauri::ipc::InvokeResolver](https://docs.rs/tauri/latest/tauri/ipc/struct.InvokeResolver.html)

### arguments <Badge type="info" text="attribute" /> <Badge type="info" text="property" /> {#pytauri-ffi-ipc-invokeresolver-arguments}

```python
arguments: _ArgumentsTypeVar
```

The bound arguments of the current command.

### resolve <Badge type="info" text="method" /> {#pytauri-ffi-ipc-invokeresolver-resolve}

```python
def resolve(value: _InvokeResponseBody) -> None
```

Consumes this `InvokeResolver` and resolves the command with the given value.

**Parameters**

| Name | Type | Description |
|---|---|---|
| `value` | `_InvokeResponseBody` | The value to resolve the command with.  - If `str`, it will be serialized as JSON on the frontend. - If `bytes`, it will be sent as `ArrayBuffer` to the frontend. |

### reject <Badge type="info" text="method" /> {#pytauri-ffi-ipc-invokeresolver-reject}

```python
def reject(value: str) -> None
```

Consumes this `InvokeResolver` and rejects the command with the given value.

## JavaScriptChannelId <Badge type="info" text="class" /> {#pytauri-ffi-ipc-javascriptchannelid}

```python
class JavaScriptChannelId
```

[tauri::ipc::JavaScriptChannelId](https://docs.rs/tauri/latest/tauri/ipc/struct.JavaScriptChannelId.html)

### from_str <Badge type="info" text="method" /> <Badge type="info" text="staticmethod" /> {#pytauri-ffi-ipc-javascriptchannelid-from_str}

```python
def from_str(value: str, /) -> JavaScriptChannelId
```

Parse a string to a `JavaScriptChannelId`.

**Raises**

- `ValueError`: If the string is ivnalid.
- `TypeError`: If the `value` is not a string.

### channel_on <Badge type="info" text="method" /> {#pytauri-ffi-ipc-javascriptchannelid-channel_on}

```python
def channel_on(webview: Webview, /) -> Channel
```

Gets a `Channel` for this channel ID on the given `Webview`.

## ParametersType <Badge type="info" text="class" /> {#pytauri-ffi-ipc-parameterstype}

```python
class ParametersType
```

**Bases:** `TypedDict`

The parameters of a command.

You can use this with [Invoke.bind_to](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-invoke-bind_to).
All keys are optional. If a key exists, it will be assigned a value corresponding to
[ResolvedArgumentsType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-resolvedargumentstype).

### body <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-parameterstype-body}

```python
body: Any
```

Whatever. We just use the `key`, not the `value`.

### app_handle <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-parameterstype-app_handle}

```python
app_handle: Any
```

Whatever. We just use the `key`, not the `value`.

### webview_window <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-parameterstype-webview_window}

```python
webview_window: Any
```

Whatever. We just use the `key`, not the `value`.

### headers <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-parameterstype-headers}

```python
headers: Any
```

Whatever. We just use the `key`, not the `value`.

### states <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-parameterstype-states}

```python
states: dict[str, type[Any]]
```

A dictionary of state classes.

## ResolvedArgumentsType <Badge type="info" text="class" /> {#pytauri-ffi-ipc-resolvedargumentstype}

```python
class ResolvedArgumentsType
```

**Bases:** `_BaseArgumentsType`

The resolved arguments of a invoked command.

It contains the resolved values of the parameters in [ParametersType](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-parameterstype).

### states <Badge type="info" text="attribute" /> {#pytauri-ffi-ipc-resolvedargumentstype-states}

```python
states: dict[str, Annotated[Any, State()]]
```

The value is an instance of the state class in [ParametersType.states](/reference/python/pytauri.ffi.ipc#pytauri-ffi-ipc-parameterstype-states).

## State <Badge type="info" text="class" /> {#pytauri-ffi-ipc-state}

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
