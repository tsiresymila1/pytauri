"""The conversion in another process says the same as in this one."""

import subprocess
from pathlib import Path

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services import apart, convert

WALLS = Path(__file__).parent / "walls.ifc"


def test_same_scene_as_here(tmp_path: Path) -> None:
    src = tmp_path / "Été.ifc"
    src.write_bytes(WALLS.read_bytes())
    assert apart.to_glb(src, tmp_path / "out") == convert.to_glb(src, tmp_path / "out")


def test_errors_for_the_user_come_back(tmp_path: Path) -> None:
    with pytest.raises(SceneError, match=r"file not found.*là\.ifc"):
        apart.to_glb(tmp_path / "là.ifc", tmp_path)


def test_a_crash_is_said(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def crash(args: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, -11, b"", b"")

    monkeypatch.setattr(subprocess, "run", crash)
    with pytest.raises(SceneError, match=r"cannot read walls\.ifc"):
        apart.to_glb(WALLS, tmp_path)
