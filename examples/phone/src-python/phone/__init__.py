"""Phone: what a phone can do, from Python only (pytauri-next example).

The sensors, the camera, notifications, and a service that goes on when the app is closed.
On a computer, the same app runs and says what is missing.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from pydantic import BaseModel
from pytauri_wheel import (
    AppHandle,
    Commands,
    Emitter,
    InvokeException,
    Manager,
    background,
    camera,
    device,
    notifications,
    run,
    sensors,
)
from pytauri_wheel.mobile import MobilePluginError

from phone.poster import poster

commands = Commands()  # next to app.toml


class About(BaseModel):
    """What the app runs on."""

    model: str
    battery: float | None
    sensors: list[str]
    walking: bool


@commands.command()
async def about() -> About:
    """The phone, and whether the service runs."""
    battery = await device.battery()
    return About(
        model=(await device.info()).model,
        battery=battery and battery.level,
        sensors=list(await sensors.available()),
        walking=await walk.running(),
    )


# --- the gyroscope


@commands.event("rotation")
class Rotation(BaseModel):
    """Radians per second around the axes of the phone."""

    x: float
    y: float
    z: float


_gyroscope: asyncio.Task[None] | None = None


@commands.command()
async def start_gyroscope(app_handle: AppHandle) -> None:
    """Send `rotation` events until `stop_gyroscope`."""
    global _gyroscope

    async def watch() -> None:
        async with sensors.watch("gyroscope", rate=60) as values:
            async for x, y, z in values:
                Emitter.emit(app_handle, "rotation", Rotation(x=x, y=y, z=z))

    if "gyroscope" not in await sensors.available():
        raise InvokeException("there is no gyroscope here")
    await stop_gyroscope()
    _gyroscope = asyncio.create_task(watch())


@commands.command()
async def stop_gyroscope() -> None:
    """Stop the sensor: it uses the battery."""
    if _gyroscope is not None:
        _gyroscope.cancel()


# --- the camera


@commands.command()
async def photo(app_handle: AppHandle) -> bytes:
    """Take a picture; returns it as a JPEG, drawn like a poster by Pillow."""
    path = Manager.path(app_handle).app_cache_dir() / "picture.jpg"
    try:
        if not await camera.take_picture(path):
            raise InvokeException("no picture taken")
        await device.vibrate(40)
        return await asyncio.to_thread(poster, path)
    except MobilePluginError as e:
        raise InvokeException(str(e)) from e
    finally:
        path.unlink(missing_ok=True)


# --- in the background


@background.service(title="Walk", text="0 s")
async def walk(limit: int) -> None:
    """Count the seconds of a walk, also when the app is closed."""
    for seconds in range(limit + 1):
        background.update(text=f"{seconds} s", progress=seconds / limit)
        background.send({"seconds": seconds})
        await asyncio.sleep(1)
    await notifications.show(
        "Walk", f"{limit} seconds done", actions={"again": "Walk again"}
    )


@background.every(hours=1)
async def reminder() -> None:
    """Once an hour, if the user wants it."""
    await notifications.show("Phone", "Time to walk?", channel="Reminders")


@commands.command()
async def start_walk() -> None:
    """Start the service, with its notification."""
    await notifications.request_permission()  # iOS asks only once: now, not at the end
    await walk.start(limit=30)


@commands.command()
async def stop_walk() -> None:
    """Stop the service."""
    await walk.stop()


@commands.command()
async def remind(body: bool) -> None:
    """Turn the hourly reminder on or off."""
    await (reminder.schedule() if body else reminder.cancel())


@commands.event("walked")
class Walked(BaseModel):
    """Sent by the service each second, while the app is open."""

    seconds: int


async def relay_walk(app_handle: AppHandle) -> None:
    """From the process of the service to the page."""
    async with background.messages() as messages:
        async for message in messages:
            Emitter.emit(app_handle, "walked", Walked(**message))


async def answer_taps(_: AppHandle) -> None:
    """The buttons of the notifications."""
    async with notifications.opened() as taps:
        async for tap in taps:
            if tap.action == "again":
                await walk.start(limit=30)


@asynccontextmanager
async def lifespan(_: AppHandle) -> AsyncIterator[None]:
    """Stop the sensor with the app."""
    yield
    await stop_gyroscope()


def main() -> int:
    """Run the app."""
    return run(commands, background=[relay_walk, answer_taps], lifespan=lifespan)
