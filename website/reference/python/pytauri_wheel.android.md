---
outline: [2, 3]
---

# pytauri_wheel.android

Android features written in Kotlin, called from Python.

A Python package with an `android/` directory holding a `plugin.toml` and Kotlin files is an
Android plugin (`pytauri-next plugin new NAME --android` creates one):
`pytauri-next android build` compiles the Kotlin into the app.

```python
from pytauri_wheel.android import AndroidPlugin

sensors = AndroidPlugin("sensors")


@commands.command()
async def battery() -> int:
    return await sensors.call("battery")


async with sensors.stream("gyroscope") as events:
    async for event in events:
        print(event["x"])
```

The usual ones are ready: [`pytauri_wheel.notifications`](/reference/python/pytauri_wheel.notifications), [`pytauri_wheel.background`](/reference/python/pytauri_wheel.background),
[`pytauri_wheel.device`](/reference/python/pytauri_wheel.device).

## IS_ANDROID <Badge type="info" text="attribute" /> {#pytauri_wheel-android-is_android}

```python
IS_ANDROID = hasattr(sys, 'getandroidapilevel')
```

Whether the app runs on Android: the plugins only exist there.

## AndroidPlugin <Badge type="info" text="class" /> {#pytauri_wheel-android-androidplugin}

```python
AndroidPlugin(name: str)
```

The Kotlin plugin `name`, as declared in its `plugin.toml`.

### name <Badge type="info" text="attribute" /> {#pytauri_wheel-android-androidplugin-name}

```python
name = name
```

### call_sync <Badge type="info" text="method" /> {#pytauri_wheel-android-androidplugin-call_sync}

```python
def call_sync(command: str, args: Optional[Mapping[str, Any]] = None) -> Any
```

Run the Kotlin method `command` (`@Command`) and wait for its answer.

`args` are read with `call.string("name")`, `call.int("name")`... In a coroutine,
use [call](/reference/python/pytauri_wheel.android#pytauri_wheel-android-androidplugin-call).

### call <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-android-androidplugin-call}

```python
async def call(command: str, args: Optional[Mapping[str, Any]] = None) -> Any
```

Like [call_sync](/reference/python/pytauri_wheel.android#pytauri_wheel-android-androidplugin-call_sync), in a coroutine.

### listen <Badge type="info" text="method" /> {#pytauri_wheel-android-androidplugin-listen}

```python
def listen(
    command: str,
    on_event: Callable[[Any], None],
    args: Optional[Mapping[str, Any]] = None,
) -> Callable[[], None]
```

Run `command`, then call `on_event`, from another thread, with what it sends.

Returns the function that stops it (`call.onClose { }` in Kotlin).

### stream <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-android-androidplugin-stream}

```python
async def stream(command: str, args: Optional[Mapping[str, Any]] = None, *, size: int = 256) -> AsyncIterator[AsyncIterator[Any]]
```

The events of `command`, for `async for`, until the end of the `async with`.

When they come faster than they are read, only the last `size` are kept.

### request_permission <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-android-androidplugin-request_permission}

```python
async def request_permission(*names: str = ()) -> bool
```

Ask the user for permissions (`android.permission.CAMERA`), if needed.

`plugin.toml` lists them too. Android shows its dialog the first times only;
returns whether they are granted.

## AndroidPluginError <Badge type="info" text="class" /> {#pytauri_wheel-android-androidpluginerror}

```python
class AndroidPluginError
```

**Bases:** `RuntimeError`

The Kotlin side raised an exception, or there is no such plugin.
