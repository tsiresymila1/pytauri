"""The phone, or the computer: battery, network, vibration, flashlight, share sheet.

```toml
# app.toml
[plugins.device]
```

```python
from pytauri_wheel import device

if (battery := await device.battery()) and battery.level < 0.2:
    ...
await device.vibrate(30)
await device.share(path=report)
```

What a device does not have raises
[MobilePluginError][pytauri_wheel.mobile.MobilePluginError] on a phone. On a computer, the
functions that only make sense on a phone do nothing, but `share()`, which raises
`NotImplementedError`.
"""

import locale
import mimetypes
import platform
from dataclasses import dataclass
from os import PathLike, fspath
from typing import Literal, Optional, Union

from pytauri_wheel.mobile import IS_MOBILE, MobilePlugin

__all__ = [
    "BatteryState",
    "DeviceInfo",
    "battery",
    "info",
    "keep_awake",
    "network",
    "share",
    "torch",
    "vibrate",
]

_native = MobilePlugin("pytauri-device")


@dataclass(frozen=True)
class DeviceInfo:
    """What the app runs on."""

    model: str
    system: str
    """`Android`, `iOS`, `Darwin`, `Windows` or `Linux`."""
    version: str
    language: str
    """Like `fr-FR`."""


@dataclass(frozen=True)
class BatteryState:
    """The state of the battery."""

    level: float
    """From 0 to 1."""
    charging: bool


async def info() -> DeviceInfo:
    """The device and its system."""
    if IS_MOBILE:
        return DeviceInfo(**await _native.call("info"))
    language = (locale.getlocale()[0] or "en-US").replace("_", "-")
    return DeviceInfo(
        platform.machine(), platform.system(), platform.release(), language
    )


async def battery() -> Optional[BatteryState]:
    """The battery; `None` on a computer, and in the iOS simulator."""
    state = await _native.call("battery") if IS_MOBILE else None
    return state and BatteryState(**state)


async def network() -> Optional[Literal["wifi", "cellular", "other"]]:
    """How the device reaches the internet; `None` without. `other` on a computer."""
    return await _native.call("network") if IS_MOBILE else "other"


async def vibrate(milliseconds: int = 50) -> None:
    """Vibrate; an iPhone only has a short and a long vibration."""
    if IS_MOBILE:
        await _native.call("vibrate", {"milliseconds": milliseconds})


async def torch(on: bool) -> None:
    """Turn the flashlight on or off."""
    if IS_MOBILE:
        await _native.call("torch", {"on": on})


async def keep_awake(on: bool) -> None:
    """Keep the screen on while the app is shown."""
    if IS_MOBILE:
        await _native.call("keepAwake", {"on": on})


async def share(
    text: Optional[str] = None,
    *,
    path: Optional[Union[str, "PathLike[str]"]] = None,
    mime: Optional[str] = None,
) -> None:
    """Send a text or a file to another app, that the user chooses."""
    if not IS_MOBILE:
        raise NotImplementedError("`share` only exists on a phone")
    if mime is None:
        mime = (mimetypes.guess_type(path)[0] if path else "text/plain") or "*/*"
    file = None if path is None else fspath(path)
    await _native.call("share", {"text": text, "path": file, "mime": mime})
