"""Pictures and videos, taken with the camera app of the phone: no permission is needed.

```toml
# app.toml
[plugins.camera]
```

```python
from pytauri_wheel import camera

if await camera.take_picture(directory / "photo.jpg"): ...
```
"""

from os import PathLike, fspath
from typing import Union

from pytauri_wheel.android import AndroidPlugin

__all__ = ["record_video", "take_picture"]

_android = AndroidPlugin("pytauri-camera")


async def take_picture(path: Union[str, "PathLike[str]"]) -> bool:
    """Write a JPEG picture to `path`; `False` if the user gave up."""
    return bool(await _android.call("capture", {"path": fspath(path), "video": False}))


async def record_video(path: Union[str, "PathLike[str]"]) -> bool:
    """Write an MP4 video to `path`; `False` if the user gave up."""
    return bool(await _android.call("capture", {"path": fspath(path), "video": True}))
