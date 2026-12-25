"""Pictures from the camera: `android/CameraPlugin.kt`, then Pillow."""

import io
import uuid
from pathlib import Path

from anyio import to_thread
from PIL import Image, ImageOps
from pytauri_wheel.android import AndroidPlugin

_plugin = AndroidPlugin("camera")


async def poster(directory: Path) -> bytes:
    """Take a picture with the phone's camera app; returns a four-color JPEG of it."""
    if not await _plugin.request_permission("camera"):
        raise PermissionError(
            "the camera is not allowed: see the settings of the phone"
        )
    path = directory / f"{uuid.uuid4()}.jpg"
    try:
        await _plugin.call("takePicture", {"path": str(path)})
        return await to_thread.run_sync(_poster, path)
    finally:
        path.unlink(missing_ok=True)


def _poster(path: Path) -> bytes:
    with Image.open(path) as picture:
        picture.draft("RGB", (1200, 1200))  # decoded at a lower size: much faster
        upright = ImageOps.exif_transpose(picture).convert("L")
    upright.thumbnail((900, 900))
    levels = ImageOps.posterize(ImageOps.autocontrast(upright), 2)
    colored = ImageOps.colorize(levels, "#1b2a49", "#ffe8b0", mid="#e4572e")
    out = io.BytesIO()
    colored.save(out, "JPEG", quality=85)
    return out.getvalue()
