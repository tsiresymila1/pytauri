"""The sensors of a phone, as streams.

```toml
# app.toml
[plugins.sensors]
```

```python
from pytauri_wheel import sensors

async with sensors.watch("gyroscope", rate=60) as values:
    async for x, y, z in values: ...
```

They stop while the app is hidden, to save the battery.
"""

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from typing import Literal

from pytauri_wheel.mobile import IS_MOBILE, MobilePlugin

__all__ = ["Kind", "available", "watch"]

Kind = Literal[
    "accelerometer",
    "gravity",
    "gyroscope",
    "light",
    "magnetometer",
    "pressure",
    "proximity",
]
"""m/s², m/s², rad/s, lux, µT, hPa, cm. The last ones of `light`, `pressure` and `proximity`
have one value; the others x, y and z. An iPhone does not give `light`."""

_native = MobilePlugin("pytauri-sensors")


async def available() -> list[Kind]:
    """The sensors of the device; none on a computer."""
    return await _native.call("available") if IS_MOBILE else []


def watch(
    kind: Kind, *, rate: float = 30
) -> AbstractAsyncContextManager[AsyncIterator[list[float]]]:
    """The values of a sensor, about `rate` times a second (at most 200)."""
    return _native.stream("watch", {"kind": kind, "rate": rate})
