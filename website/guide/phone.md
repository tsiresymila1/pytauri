# Phone Features

What a phone can do, from Python. There is no Kotlin to write.

## Always the same three steps

**1. Turn the feature on**, at the end of `src-python/my_app/app.toml`:

```toml
[plugins.device]
```

**2. Import its module** in Python:

```python
from pytauri_wheel import device
```

**3. Use it** in a command, with `await`:

```python
@commands.command()
async def buzz() -> None:
    """The page calls it with `api.buzz()`."""
    await device.vibrate(50)
```

The line of `app.toml` also adds the **permissions** to your app, and only those of the features that you turn on.
Users see them on Google Play: turn on what you need, not everything.

### On an iPhone, say why

iOS shows a sentence of yours when it asks for a permission, and Apple reads it. Write it in the same table, with
`reason`:

```toml
[plugins.camera]
reason = "To scan the bar code of a product."

[plugins.location]
reason = "To show the shops around you."
```

`camera`, `location`, `sensors` and `biometric` have one.

## The list

| Feature | In `app.toml` | Module | On a computer |
| --- | --- | --- | --- |
| [Notifications](android-notifications.md) | `[plugins.notification]` | `notifications` | title and text |
| [Work when the app is closed](android-background.md) | `[plugins.background]` | `background` | while the app is open |
| [Color of the bars, fullscreen, orientation](android-customize.md#while-the-app-runs) | nothing | `screen` | fullscreen only |
| [Vibration, battery, network, flashlight, sharing](android-hardware.md#device) | `[plugins.device]` | `device` | does nothing; sharing is an error |
| [Camera](android-hardware.md#camera) | `[plugins.camera]` | `camera` | an error |
| [GPS](android-hardware.md#location) | `[plugins.location]` | `location` | an error |
| [Gyroscope, accelerometer, light...](android-hardware.md#sensors) | `[plugins.sensors]` | `sensors` | there is none |
| [Fingerprint, Face ID](android-hardware.md#fingerprint) | `[plugins.biometric]` | `biometric` | not available |

Files, SQL, HTTP, opening a link and the clipboard are the [usual plugins](plugins.md): they work on phones too.

::: tip Needs pytauri-next-wheel 0.9.18
0.9.20 on iPhones.
:::

## The same app on a computer

To know where the app runs:

```python
from pytauri_wheel.mobile import IS_ANDROID, IS_IOS, IS_MOBILE

if IS_MOBILE:  # Android or iOS
    ...
```

When a feature fails (no flashlight, no camera app...), it raises `MobilePluginError`. To show the reason in the
page, raise an `InvokeException`:

```python
from pytauri_wheel import InvokeException, device
from pytauri_wheel.mobile import MobilePluginError


@commands.command()
async def light(body: bool) -> None:
    try:
        await device.torch(body)
    except MobilePluginError as e:
        raise InvokeException(str(e)) from e
```

```ts
try {
  await api.light(true);
} catch (reason) {
  alert(reason);
}
```

## A complete example

[`examples/phone`](https://github.com/tsiresymila1/pytauri/tree/main/examples/phone) uses the gyroscope, the camera, a
service and notifications, in one Python file. Something else? [Write it in Kotlin](android-kotlin.md), or [in Swift](ios-swift.md).
