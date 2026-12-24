"""Conversion and demo scene, called directly (no window, no pytauri)."""

from pathlib import Path

import pytest
import trimesh
from scene_viewer.errors import SceneError
from scene_viewer.services import convert, demo


def test_big_mesh_is_simplified_and_cached(tmp_path: Path) -> None:
    src = tmp_path / "ball.stl"
    trimesh.creation.icosphere(subdivisions=6).export(src)  # 81 920 faces
    info = convert.to_glb(src, tmp_path / "out", max_faces=5_000)
    assert info.faces_before == 81_920
    assert info.faces <= 5_000
    assert trimesh.load(info.path, force="scene").geometry  # a valid .glb
    assert convert.to_glb(src, tmp_path / "out", max_faces=5_000).path == info.path


def test_bad_files_are_user_errors(tmp_path: Path) -> None:
    with pytest.raises(SceneError, match="unsupported format"):
        convert.to_glb(tmp_path / "a.fbx", tmp_path)
    with pytest.raises(SceneError, match="not found"):
        convert.to_glb(tmp_path / "missing.obj", tmp_path)
    (tmp_path / "junk.ply").write_bytes(b"not a mesh")
    with pytest.raises(SceneError):
        convert.to_glb(tmp_path / "junk.ply", tmp_path)


def test_demo_scene(tmp_path: Path) -> None:
    info = demo.build(tmp_path)
    assert info.meshes > 10
    assert Path(info.path).stat().st_size > 1_000


def test_ifc_keeps_colours_and_stands_upright(tmp_path: Path) -> None:
    pytest.importorskip("ifcopenshell")
    src = Path(__file__).parent / "walls.ifc"  # 3 walls, 3 m high, the first one red
    info = convert.to_glb(src, tmp_path)
    scene = trimesh.load(info.path, force="scene")
    assert info.meshes == 3
    assert scene.extents[1] == pytest.approx(3)
    colours = [
        tuple(g.visual.material.baseColorFactor) for g in scene.geometry.values()
    ]
    assert (204, 51, 26, 255) in colours
