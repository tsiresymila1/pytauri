"""Photos sent by the page."""

from pathlib import Path

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services import photo

JPEG = b"\xff\xd8\xff\xe0 and the rest"


def test_a_photo_is_written_as_it_came(tmp_path: Path) -> None:
    assert photo.save(tmp_path / "été.jpg", JPEG).read_bytes() == JPEG


def test_wrong_photos_are_refused(tmp_path: Path) -> None:
    with pytest.raises(SceneError, match=".jpg or a .png"):
        photo.save(tmp_path / "script.sh", JPEG)
    with pytest.raises(SceneError, match="did not send"):
        photo.save(tmp_path / "a.png", JPEG)
    with pytest.raises(SceneError, match="cannot write"):
        photo.save(tmp_path / "nowhere/a.jpg", JPEG)
