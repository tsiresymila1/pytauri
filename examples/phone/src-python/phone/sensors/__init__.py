"""The gyroscope and the battery: `android/SensorsPlugin.kt`."""

from collections.abc import Callable
from typing import Any

from pytauri_wheel.android import AndroidPlugin

_plugin = AndroidPlugin("sensors")


async def info() -> dict[str, Any]:
    """The `model` of the phone and its `battery`, in percent."""
    return await _plugin.call("info")


async def start_gyroscope(on_event: Callable[[dict[str, float]], None]) -> None:
    """Call `on_event` with `x`, `y`, `z` (rad/s), about 60 times a second."""
    await _plugin.call("startGyroscope", on_event=on_event)


async def stop_gyroscope() -> None:
    """No more events."""
    await _plugin.call("stopGyroscope")
