"""The commands, on a computer: the Android side is missing, or replaced."""

import io
from pathlib import Path
from unittest.mock import MagicMock

import phone
import pytest
from phone.poster import poster
from PIL import Image
from pytauri_wheel import InvokeException, Manager
from pytauri_wheel.testing import invoke


def test_a_computer_has_no_sensors(commands: phone.Commands) -> None:
    about = invoke(commands, "about")
    assert about["model"]
    assert about["battery"] is None
    assert about["sensors"] == []
    assert about["walking"] is False


def test_the_gyroscope_is_missing(
    commands: phone.Commands, app_handle: MagicMock
) -> None:
    with pytest.raises(InvokeException, match="gyroscope"):
        invoke(commands, "start_gyroscope", app_handle=app_handle)


def test_the_poster_is_small(tmp_path: Path) -> None:
    path = tmp_path / "a.jpg"
    Image.linear_gradient("L").convert("RGB").resize((2000, 1000)).save(path)
    with Image.open(io.BytesIO(poster(path))) as image:
        assert image.size == (900, 450)


def test_no_picture_taken(
    commands: phone.Commands,
    app_handle: MagicMock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def cancelled(_path: Path) -> bool:
        return False

    monkeypatch.setattr(phone.camera, "take_picture", cancelled)
    paths = MagicMock()
    paths.app_cache_dir.return_value = tmp_path
    monkeypatch.setattr(Manager, "path", lambda _: paths)
    with pytest.raises(InvokeException, match="no picture"):
        invoke(commands, "photo", app_handle=app_handle)
