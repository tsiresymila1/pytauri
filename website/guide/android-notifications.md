# Notifications

```toml
# app.toml
[plugins.notification]
```

```python
from pytauri_wheel import notifications
```

## Show one

```python
@commands.command()
async def finish() -> None:
    await notifications.show("Backup", "42 files saved")
```

The first time, Android asks the user if your app may send notifications. If they refuse, `show()` does nothing and
returns `None`: your app goes on.

::: tip When to ask
Ask when the user understands why, not when the app opens: a refusal is hard to undo. `show()` asks at the right
moment. To ask earlier: `await notifications.request_permission()`.
:::

## Replace it, remove it

`show()` returns a number. Give it back with `id=` to change the notification instead of adding one:

```python
number = await notifications.show("Download", "Starting...", progress=0, ongoing=True)
for step in range(1, 11):
    await asyncio.sleep(1)
    await notifications.show(
        "Download", f"{step * 10} %", id=number, progress=step / 10, ongoing=True
    )
await notifications.cancel(number)
```

`progress` shows a bar, from 0 to 1. `ongoing=True` means that the user cannot swipe it away.

## Buttons, and what the user touched

```python
await notifications.show(
    "New message",
    "Ada: see you at 6?",
    actions={"reply": "Reply", "mute": "Mute"},  # name -> what the user reads
    data={"chat": 12},  # anything you want to get back
)
```

A tap opens your app. To know what was touched, add a loop next to your commands, and give it to `run()`:

```python
async def taps(app_handle: AppHandle) -> None:
    async with notifications.opened() as opened:
        async for tap in opened:
            print(tap.action, tap.data)  # "reply", {"chat": 12}


def main() -> int:
    return run(commands, background=[taps])
```

`tap.action` is `None` when the user touched the notification itself, not a button. It also works when the tap
started the app.

To tell the page, send it an event:

```python
from pytauri_wheel import Emitter

Emitter.emit_str(app_handle, "chat", str(tap.data["chat"]))
```

```ts
import { listen } from "pytauri-next";

listen<number>("chat", (event) => openChat(event.payload));
```

## Later

```python
from datetime import datetime, timedelta

await notifications.show("Tea", "It is ready!", at=datetime.now() + timedelta(minutes=5))
```

It comes even if the app is closed, but Android may delay it by some minutes to save the battery, and forgets it if the
phone restarts. For something regular, use [a periodic task](android-background.md#every-hour-every-day).

## Look and sound

```python
await notifications.show(
    "Alarm",
    "The door is open",
    channel="Alarms",  # a category: the user can turn off each one in the settings
    important=True,  # with a sound, over the other apps
    image=picture,  # the path of a picture file
)
```

Android decides once and for all if a channel is important, the first time that you use it. To change it, use another
name.

**The small icon** is drawn in one color by Android: by default, a bell. To use yours, put a white drawing on a
transparent background in `src-android/app/src/main/res/drawable/ic_notification.xml`. Android Studio makes one from
an SVG file: open the folder `src-android`, then right-click on `res` → **New → Vector Asset**.

## On a computer

The title and the text are shown by the system. The rest is ignored, and `at=` is an error.

## On an iPhone

The same code. What changes:

- iOS asks for the permission **once**. Ask when the user understands why, with `await
  notifications.request_permission()`, rather than when the first notification comes;
- there is no bar (`progress`) and no notification that stays (`ongoing`): they are ignored;
- a `channel` only puts the notifications together; `important` adds the sound;
- the icon is the one of the app;
- `at` is exact, and survives a restart of the phone.
