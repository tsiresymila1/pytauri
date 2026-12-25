# Camera, GPS, Sensors, Fingerprint

Each part starts with the lines to add at the end of `app.toml`. If it is new for you, read
[Phone Features](phone.md) first: it takes two minutes.

## Device

```toml
[plugins.device]
```

```python
from pytauri_wheel import device

await device.vibrate(50)  # milliseconds
await device.torch(True)  # the flashlight; False to turn it off
await device.keep_awake(True)  # the screen stays on, for a recipe or a map

battery = await device.battery()
if battery:  # None on a computer
    print(battery.level, battery.charging)  # 0.8, False

print(await device.network())  # "wifi", "cellular", "other", or None without internet

info = await device.info()
print(info.model, info.system, info.version)  # "Google Pixel 6", "Android", "17"
```

### Share

Android's sheet opens, and the user chooses WhatsApp, Gmail...

```python
await device.share("Look at this!")  # a text
await device.share(path=photo)  # a file
```

## Camera

```toml
[plugins.camera]
```

It opens the camera app of the phone, then gives you the picture. There is no permission to ask.

```python
from pytauri_wheel import camera, data_dir


@commands.command()
async def photo() -> bytes:
    """Take a picture, and give it to the page."""
    path = data_dir() / "photo.jpg"
    if not await camera.take_picture(path):  # the user pressed Back
        raise InvokeException("no picture")
    return path.read_bytes()
```

```ts
const picture = await api.photo();
const image = document.createElement("img");
image.src = URL.createObjectURL(new Blob([picture], { type: "image/jpeg" }));
image.style.width = "100%";
document.body.append(image);
```

`camera.record_video(path)` does the same for a video, in MP4.

::: tip The picture is very big
A phone makes pictures of several MB. Make it smaller before you show or send it, with
[Pillow](https://pillow.readthedocs.io) (`uv add pillow`):

```python
from PIL import Image, ImageOps

with Image.open(path) as picture:
    picture = ImageOps.exif_transpose(picture)  # upright
    picture.thumbnail((1200, 1200))
    picture.save(path)
```
:::

## Location

```toml
[plugins.location]
```

```python
from pytauri_wheel import location


@commands.command()
async def where() -> str:
    try:
        here = await location.current()
    except PermissionError:
        raise InvokeException("allow the location in the settings of the phone") from None
    except TimeoutError:
        raise InvokeException("no signal: go near a window") from None
    return f"{here.latitude}, {here.longitude} (within {here.accuracy:.0f} m)"
```

The first time, Android asks the user, who may also give an approximate place. To follow a move:

```python
async with location.watch(meters=10) as positions:  # each time it moves by 10 m
    async for position in positions:
        print(position.latitude, position.longitude, position.speed)
```

To go on when the app is closed, put this loop in a [service](android-background.md#a-service), with
`service_type = "location"`.

On an emulator, you choose the place: click the **...** of its bar, then **Location**.

## Sensors

```toml
[plugins.sensors]
```

```python
from pytauri_wheel import sensors

async with sensors.watch("accelerometer", rate=30) as values:  # 30 times per second
    async for x, y, z in values:
        if abs(x) + abs(y) + abs(z) > 30:
            print("shaken!")
```

| Name | Gives |
| --- | --- |
| `accelerometer` | the moves, with the gravity (x, y, z in m/s²) |
| `gravity` | where the ground is (x, y, z in m/s²) |
| `gyroscope` | the rotations (x, y, z in radians per second) |
| `magnetometer` | the magnetic field, for a compass (x, y, z in µT) |
| `light` | the light around (lux) |
| `pressure` | the pressure of the air (hPa) |
| `proximity` | something near the screen (cm) |

`await sensors.available()` gives those of the phone. For `light`, `pressure` and `proximity`, only the first number has a
meaning. The sensors pause when the app is not on the screen.

Such a loop never ends: run it next to the commands, with `run(commands, background=[...])`, and send the values to the page
with `Emitter`, like [here](android-notifications.md#buttons-and-what-the-user-touched).

## Fingerprint

```toml
[plugins.biometric]
```

```python
from pytauri_wheel import biometric


@commands.command()
async def unlock() -> bool:
    if not await biometric.available():  # no fingerprint, no face, no code
        return True
    return await biometric.authenticate("Open your diary")
```

If the finger is not recognized, the user can use the code of the phone. The result is `False` if they give up.

::: warning It protects the door, not the files
It checks who holds the phone. It does not encrypt your data.
:::

## On an iPhone

The same code, and [a sentence](phone.md#on-an-iphone-say-why) for each permission. What changes:

- `device.vibrate()` only knows a short tap and a long vibration (more than 100 ms);
- `device.battery()` is `None` in the simulator;
- the camera asks for a permission, and the videos one more for the sound;
- there is no `light` sensor; `proximity` only says near (0) or far (5);
- Face ID or Touch ID, then the code of the iPhone.

The simulator has no sensor and no flashlight, and its camera takes no picture.
