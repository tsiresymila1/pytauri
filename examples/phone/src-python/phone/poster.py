"""A picture in four colors, with Pillow."""

import io
from pathlib import Path

from PIL import Image, ImageOps


def poster(path: Path) -> bytes:
    """The picture `path` as a JPEG."""
    with Image.open(path) as picture:
        picture.draft("RGB", (1200, 1200))  # decoded at a lower size: much faster
        upright = ImageOps.exif_transpose(picture).convert("L")
    upright.thumbnail((900, 900))
    levels = ImageOps.posterize(ImageOps.autocontrast(upright), 2)
    colored = ImageOps.colorize(levels, "#1b2a49", "#ffe8b0", mid="#e4572e")
    out = io.BytesIO()
    colored.save(out, "JPEG", quality=85)
    return out.getvalue()
