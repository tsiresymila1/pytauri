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
    return (await sensors.call("battery"))["level"]
```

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
def call_sync(
    command: str,
    args: Optional[Mapping[str, Any]] = None,
    *,
    on_event: Optional[Callable[[Any], None]] = None,
) -> Any
```

Run the Kotlin method `command` (`@Command`) and wait for its answer.

`args` fills the class given to `invoke.parseArgs`. `on_event` is called, from
another thread, with each object sent to the `channel` of these arguments
(`lateinit var channel: Channel`): sensors, progress... Not from `setup`: the
app must be started. In a coroutine, use [call](/reference/python/pytauri_wheel.android#pytauri_wheel-android-androidplugin-call).

### call <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-android-androidplugin-call}

```python
async def call(
    command: str,
    args: Optional[Mapping[str, Any]] = None,
    *,
    on_event: Optional[Callable[[Any], None]] = None,
) -> Any
```

Like [call_sync](/reference/python/pytauri_wheel.android#pytauri_wheel-android-androidplugin-call_sync), in a coroutine.

### request_permission <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-android-androidplugin-request_permission}

```python
async def request_permission(alias: str) -> bool
```

Ask the user for the permission `alias` (`@Permission` of the Kotlin class).

Android shows its dialog the first times only; returns whether it is granted.

## AndroidPluginError <Badge type="info" text="class" /> {#pytauri_wheel-android-androidpluginerror}

```python
class AndroidPluginError
```

**Bases:** `RuntimeError`

The Kotlin side rejected a call, or there is no such plugin.
