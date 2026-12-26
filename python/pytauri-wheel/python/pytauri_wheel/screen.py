"""The screen of a phone: the color of its bars, fullscreen, orientation.

```python
from pytauri_wheel import screen

await screen.set_bars("#17191c")
await screen.set_fullscreen(True)
await screen.set_orientation("landscape")
```

The page can do it too, without a command of the app:

```ts
import { setBars, setFullscreen, setOrientation } from "pytauri-next/screen";

await setBars(); // the background of the page, after a change of theme
```

These settings last until the app is closed. Those of its start are in `app.toml`
(`backgroundColor` of the window) and in `[tool.pytauri-next.android]` of `pyproject.toml`
(`fullscreen`, `orientation`). Nothing to enable in `app.toml`.

For now on Android; on a computer, `set_fullscreen` changes the windows of the app. The
others do nothing there, and none of them does on an iPhone.
"""

import re
from typing import Literal, Optional, get_args

from pytauri_wheel.mobile import IS_ANDROID, IS_MOBILE, MobilePlugin

__all__ = ["Orientation", "set_bars", "set_fullscreen", "set_orientation"]

Orientation = Literal["auto", "portrait", "landscape"]
"""`auto`: the page turns with the phone."""

_native = MobilePlugin("pytauri-screen")


async def set_bars(color: Optional[str]) -> None:
    """Paint the bars of the system, `#rrggbb`; their icons become white or black.

    `None`: as at the start of the app.
    """
    if color is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError(f"a color is like #17191c, not {color!r}")
    if IS_ANDROID:
        await _native.call("bars", {"color": color})


async def set_fullscreen(on: bool) -> None:
    """Hide the bars of the system, and keep the screen on (games, videos).

    A swipe from an edge shows them for a moment. The page then has the whole screen: it
    leaves room for the camera itself (`env(safe-area-inset-top)` in its CSS).
    """
    if IS_ANDROID:
        await _native.call("fullscreen", {"on": on})
    elif not IS_MOBILE:
        from pytauri import Manager  # noqa: PLC0415

        from pytauri_wheel.lib import current_app  # noqa: PLC0415

        for window in Manager.webview_windows(current_app()).values():
            window.set_fullscreen(on)


async def set_orientation(orientation: Orientation) -> None:
    """Choose how the phone is held."""
    if orientation not in get_args(Orientation):
        raise ValueError(
            f"an orientation is one of {', '.join(get_args(Orientation))}, not {orientation!r}"
        )
    if IS_ANDROID:
        await _native.call("orientation", {"value": orientation})
