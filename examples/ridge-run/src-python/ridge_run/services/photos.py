"""The pictures taken in the game."""

from datetime import datetime
from pathlib import Path

from ridge_run.errors import GameError

JPEG = b"\xff\xd8\xff"


def save(directory: Path, jpeg: bytes) -> Path:
    if not jpeg.startswith(JPEG):
        raise GameError("this is not a picture")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"Ridge Run {datetime.now():%Y-%m-%d %H.%M.%S.%f}.jpg"
    path.write_bytes(jpeg)
    return path
