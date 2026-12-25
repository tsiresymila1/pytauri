# Phone Features

What a phone can do, from Python: no Kotlin to write. Each module is turned on by a table of `app.toml`,
which also adds its permissions to the Android app, and only those.

| Table | Module | On Android | On a computer |
| --- | --- | --- | --- |
| `[plugins.notification]` | `notifications` | buttons, picture, progress, planned | title and text |
| `[plugins.background]` | `background` | goes on when the app is closed | while the app is open |
| `[plugins.device]` | `device` | battery, network, vibration, flashlight, share | `info()`, the rest does nothing |
| `[plugins.sensors]` | `sensors` | gyroscope, accelerometer, light... | none |
| `[plugins.location]` | `location` | GPS and network | an error |
| `[plugins.camera]` | `camera` | pictures and videos | an error |
| `[plugins.biometric]` | `biometric` | fingerprint, face, code | not available |

::: tip Needs pytauri-next-wheel 0.9.18
:::

[`examples/phone`](https://github.com/tsiresymila1/pytauri/tree/main/examples/phone) uses most of them.

## Notifications

```python
from pytauri_wheel import notifications

await notifications.show("Backup", "42 files saved")

await notifications.show(
    "New message",
    "Ada: see you at 6?",
    actions={"reply": "Reply", "mute": "Mute"},
    data={"chat": 12},
)
await notifications.show("Meeting", "In 10 minutes", at=meeting - timedelta(minutes=10))
```

The user is asked the first time. `show()` returns an identifier, for `cancel()` or to replace the
notification (`id=`), and `None` if notifications are refused.

A tap opens the app. This background task gets it, also when the tap started the app:

```python
async def answer(app_handle: AppHandle) -> None:
    async with notifications.opened() as taps:
        async for tap in taps:
            print(tap.action, tap.data)  # "reply", {"chat": 12}
```

Android draws the small icon in one color: put yours in
`src-android/app/src/main/res/drawable/ic_notification.xml` (white on transparent), or it is a bell.

## In the background

Android stops an app that is not on the screen. Two kinds of work go on:

```python
from pytauri_wheel import background


@background.service(title="Recording a track", text="Tap to open")
async def record(track: str) -> None:
    async with location.watch(meters=5) as positions:
        async for position in positions:
            save(track, position)
            background.update(text=f"{distance(track):.1f} km")
            background.send({"track": track})


@background.every(hours=6, network=True)
async def sync() -> None: ...
```

- **A service** starts now, from the open app, and shows a notification until it ends:
  `await record.start(track="sunday")`, `record.stop()`, `record.running()`.
- **A periodic task** runs when Android decides, to save the battery, at most every 15 minutes:
  `await sync.schedule()` once. It survives a restart of the phone.

::: warning Another process
They run in their own Python process, that Android can keep without the window (about 120 MB, freed after
the last task). They share files and databases with the app, **not variables**. The app reads what they
`send()`:

```python
async with background.messages() as messages:
    async for message in messages: ...
```
:::

Android wants to know what a service is for. `dataSync` is the default (6 hours a day at most since
Android 15); Google Play reviews this choice:

```toml
[plugins.background]
service_type = "location"   # or mediaPlayback, microphone, connectedDevice...
```

## Device

```python
from pytauri_wheel import device

battery = await device.battery()        # level from 0 to 1, charging; None on a computer
await device.network()                  # "wifi", "cellular", "other", None
await device.vibrate(30)
await device.torch(True)
await device.keep_awake(True)           # the screen stays on
await device.share("Look!", path=photo)
```

## Sensors and location

```python
from pytauri_wheel import location, sensors

async with sensors.watch("gyroscope", rate=60) as values:
    async for x, y, z in values: ...

here = await location.current()
print(here.latitude, here.longitude, here.accuracy)
```

The sensors pause while the app is hidden. The location needs the permission of the user
(`PermissionError` without it), and works without Google's services.

## Camera

```python
from pytauri_wheel import camera

if await camera.take_picture(directory / "photo.jpg"): ...
```

It opens the camera app of the phone, so there is no permission to ask.

## Fingerprint

```python
from pytauri_wheel import biometric

if await biometric.authenticate("Open the safe"): ...
```

Something else? [Write it in Kotlin](android.md#kotlin-plugins), and call it from Python.
