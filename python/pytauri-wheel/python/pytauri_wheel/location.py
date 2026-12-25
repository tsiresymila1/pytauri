"""Where the device is.

```toml
# app.toml
[plugins.location]
```

```python
from pytauri_wheel import location

here = await location.current()

async with location.watch(meters=10) as positions:
    async for position in positions: ...
```

They ask for the permission of the user, and raise `PermissionError` without it. In a
[background service][pytauri_wheel.background.service], set `service_type = "location"` in
`[plugins.background]`, and ask before with `request_permission()`.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Optional

import anyio

from pytauri_wheel.android import AndroidPlugin

__all__ = ["Position", "current", "request_permission", "watch"]

_android = AndroidPlugin("pytauri-location")


@dataclass(frozen=True)
class Position:
    """A place, at a time."""

    latitude: float
    longitude: float
    accuracy: float
    """In meters: the device is within this distance, two times out of three."""
    time: float
    """Like `time.time()`."""
    altitude: Optional[float] = None
    speed: Optional[float] = None
    """In meters per second."""


async def request_permission() -> bool:
    """Ask the user, the first times; they may only allow an approximate place."""
    return bool(await _android.call("permission"))


@asynccontextmanager
async def watch(
    *, seconds: float = 1, meters: float = 0
) -> AsyncIterator[AsyncIterator[Position]]:
    """The positions, at most every `seconds`, and after a move of `meters`.

    The first one comes at once if the device knows it, and may be old: see `time`. Those of
    the network and of the GPS are mixed: see `accuracy`.
    """
    from pytauri_wheel import background  # noqa: PLC0415

    # a background task has no window to ask in
    if (
        not background._worker  # pyright: ignore[reportPrivateUsage]
        and not await request_permission()
    ):
        raise PermissionError("the user does not allow the location")
    args = {"interval": int(seconds * 1000), "distance": meters}
    async with _android.stream("watch", args) as events:
        yield (Position(**event) async for event in events)


async def current(*, within: float = 30, max_age: float = 60) -> Position:
    """Where the device is now; `TimeoutError` if it cannot tell `within` seconds."""
    from time import time  # noqa: PLC0415

    async with watch() as positions:
        with anyio.fail_after(within):
            async for position in positions:
                if time() - position.time <= max_age:
                    return position
    raise AssertionError("the positions never end")
