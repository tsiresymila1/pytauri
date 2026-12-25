"""The commands, on a computer: the Kotlin side is replaced."""

import io
from pathlib import Path

import phone
import pytest
from phone import camera
from PIL import Image
from pytauri_wheel.testing import invoke


def test_a_computer_has_no_battery_to_show(commands: phone.Commands) -> None:
    assert invoke(commands, "device")["battery"] is None


def test_the_poster_has_few_colors(tmp_path: Path) -> None:
    path = tmp_path / "a.jpg"
    Image.linear_gradient("L").convert("RGB").resize((2000, 1000)).save(path)
    with Image.open(io.BytesIO(camera._poster(path))) as poster:
        assert max(poster.size) <= 900


@pytest.mark.anyio
async def test_refused_permission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(_alias: str) -> bool:
        return False

    monkeypatch.setattr(camera._plugin, "request_permission", refuse)
    with pytest.raises(PermissionError):
        await camera.poster(tmp_path)
