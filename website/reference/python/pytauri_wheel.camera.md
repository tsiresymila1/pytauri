---
outline: [2, 3]
---

# pytauri_wheel.camera

Pictures and videos, taken with the camera app of the phone: no permission is needed.

```toml
# app.toml
[plugins.camera]
```

```python
from pytauri_wheel import camera

if await camera.take_picture(directory / "photo.jpg"): ...
```

## record_video <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-camera-record_video}

```python
async def record_video(path: Union[str, PathLike[str]]) -> bool
```

Write an MP4 video to `path`; `False` if the user gave up.

## take_picture <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-camera-take_picture}

```python
async def take_picture(path: Union[str, PathLike[str]]) -> bool
```

Write a JPEG picture to `path`; `False` if the user gave up.
