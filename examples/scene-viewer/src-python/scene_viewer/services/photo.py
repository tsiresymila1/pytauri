"""A picture of the view, encoded by the page."""

from pathlib import Path

from scene_viewer.errors import SceneError

STARTS = {".jpg": b"\xff\xd8\xff", ".png": b"\x89PNG"}


def save(path: Path, picture: bytes) -> Path:
    start = STARTS.get(path.suffix.lower())
    if start is None:
        raise SceneError("the photo must be a .jpg or a .png file")
    if not picture.startswith(start):
        raise SceneError("the page did not send a picture of this type")
    try:
        path.write_bytes(picture)
    except OSError as e:
        raise SceneError(f"cannot write the photo: {e.strerror}") from None
    return path
