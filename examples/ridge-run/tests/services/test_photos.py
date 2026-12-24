"""Pictures are written, anything else is refused."""

from pathlib import Path

import pytest
from ridge_run.errors import GameError
from ridge_run.services import photos


def test_only_pictures_are_saved(tmp_path: Path) -> None:
    jpeg = photos.JPEG + b"..."
    first, second = (
        photos.save(tmp_path / "new", jpeg),
        photos.save(tmp_path / "new", jpeg),
    )
    assert first.read_bytes() == jpeg
    assert first != second
    with pytest.raises(GameError):
        photos.save(tmp_path, b"#!/bin/sh")
