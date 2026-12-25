"""Phone: the sensors and the camera of Android, from Python (pytauri-next example).

`sensors` and `camera` each have a side in Kotlin, in their `android/` directory:
`pytauri-next android` compiles it into the app. On a computer, the same app runs and says
what is missing.
"""

from pydantic import BaseModel
from pytauri_wheel import (
    AppHandle,
    Commands,
    Emitter,
    InvokeException,
    Manager,
    run,
)
from pytauri_wheel.android import IS_ANDROID, AndroidPluginError

from phone import camera, sensors

commands = Commands()  # next to app.toml


@commands.event("rotation")
class Rotation(BaseModel):
    """Radians per second around the axes of the phone."""

    x: float
    y: float
    z: float


class Device(BaseModel):
    """What the app runs on."""

    android: bool
    model: str
    battery: int | None


@commands.command()
async def device() -> Device:
    """The model and battery of the phone."""
    if not IS_ANDROID:
        return Device(android=False, model="a computer", battery=None)
    return Device(android=True, **await sensors.info())


@commands.command()
async def start_gyroscope(app_handle: AppHandle) -> None:
    """Send `rotation` events until `stop_gyroscope`."""

    def on_event(value: dict[str, float]) -> None:
        Emitter.emit(app_handle, "rotation", Rotation(**value))

    try:
        await sensors.start_gyroscope(on_event)
    except AndroidPluginError as e:
        raise InvokeException(str(e)) from e


@commands.command()
async def stop_gyroscope() -> None:
    """Stop the sensor: it uses the battery."""
    if IS_ANDROID:
        await sensors.stop_gyroscope()


@commands.command()
async def photo(app_handle: AppHandle) -> bytes:
    """Take a picture; returns it as a JPEG, drawn like a poster by Pillow."""
    directory = Manager.path(app_handle).app_cache_dir()
    try:
        return await camera.poster(directory)
    except (AndroidPluginError, PermissionError) as e:
        raise InvokeException(str(e)) from e


def main() -> int:
    """Run the app."""
    return run(commands)
