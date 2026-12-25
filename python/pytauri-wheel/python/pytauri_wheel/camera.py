"""Pictures and videos, taken by the user with the camera of the phone.

```toml
# app.toml
[plugins.camera]
reason = "To add a picture to your report."  # iOS asks for a permission, and shows it
```

```python
from pytauri_wheel import camera

if await camera.take_picture(directory / "photo.jpg"): ...
```
"""

from os import PathLike, fspath
from typing import Union

from pytauri_wheel.mobile import MobilePlugin

__all__ = ["record_video", "take_picture"]

_native = MobilePlugin("pytauri-camera")


async def take_picture(path: Union[str, "PathLike[str]"]) -> bool:
    """Write a JPEG picture to `path`; `False` if the user gave up."""
    return bool(await _native.call("capture", {"path": fspath(path), "video": False}))


async def record_video(path: Union[str, "PathLike[str]"]) -> bool:
    """Write an MP4 video to `path`; `False` if the user gave up."""
    return bool(await _native.call("capture", {"path": fspath(path), "video": True}))
