"""ArchiCAD exports: the shapes, where they stand, and what the file says about them."""

import sys
from pathlib import Path

import datasmith_file
import numpy as np
import pytest
import trimesh
from scene_viewer.errors import SceneError
from scene_viewer.services import convert, solids


@pytest.fixture
def tiny(tmp_path: Path) -> Path:
    pytest.importorskip("ooz", reason="needs `uv sync --extra datasmith`")
    return datasmith_file.write(tmp_path)


def test_elements_are_measured_and_put_in_storeys(tiny: Path, tmp_path: Path) -> None:
    building = convert.to_glb(tiny, tmp_path / "out").building
    assert building is not None
    assert building.name == "Tiny"
    assert [s.elevation for s in building.storeys] == [0, 3]
    wall, door, upstairs = building.elements
    assert (wall.name, wall.kind, wall.material) == ("SW - 001", "Wall", "Paint - Gray")
    assert wall.area == pytest.approx(12)
    assert wall.volume == pytest.approx(2.4)
    assert (door.kind, door.storey) == ("Door", "Level +0.00 m")
    assert door.area == pytest.approx(2)
    assert upstairs.storey == "Level +3.00 m"
    assert building.site is not None
    assert building.site.north == 90  # north along the x axis


def test_shapes_stand_in_the_world(tiny: Path, tmp_path: Path) -> None:
    scene = trimesh.load(convert.to_glb(tiny, tmp_path / "out").path, force="scene")
    paint = scene.geometry["paint|Paint - Gray"]
    owner = paint.vertex_attributes["_ELEMENT"].ravel()
    first, second = (paint.vertices[owner == i] for i in (0, 2))
    # Unreal: y to the south. The page: y up, z to the south
    assert first.min(0) == pytest.approx([3, 0, 1.9])
    assert first.max(0) == pytest.approx([7, 3, 2.1])
    assert np.ptp(second, axis=0) == pytest.approx([0.2, 3, 4])  # a quarter turn
    faces = np.arange(len(first)).reshape(-1, 3)
    assert solids.signed_volume(first, faces) == pytest.approx(2.4)  # not inside out
    grey, _, _, alpha = paint.visual.material.baseColorFactor
    assert (grey, alpha) == (pytest.approx(128, abs=1), 255)  # linear 0.214
    glass = scene.geometry["glass|Clear"].visual.material
    assert glass.baseColorFactor[3] == pytest.approx(0.3 * 255, abs=1)


def test_properties(tiny: Path) -> None:
    groups = {g.name: g.values for g in convert.properties(tiny, "w1")}
    assert groups["General"]["Layer"] == "Bearing"
    assert groups["IFC"] == {"Type": "IfcWall"}
    with pytest.raises(SceneError, match="not in the file"):
        convert.properties(tiny, "nobody")


def test_what_is_missing_is_said(
    tiny: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    door = tmp_path / "tiny_Assets/door.udsmesh"
    door.write_bytes(b"not a mesh")
    with pytest.raises(SceneError, match="not a Datasmith mesh"):
        convert.to_glb(tiny, tmp_path)
    door.unlink()
    with pytest.raises(SceneError, match="tiny_Assets"):
        convert.to_glb(tiny, tmp_path)
    monkeypatch.setitem(sys.modules, "ooz", None)
    with pytest.raises(SceneError, match="--extra datasmith"):
        convert.to_glb(tiny, tmp_path)


def test_archicad_projects_say_how_to_export(tmp_path: Path) -> None:
    with pytest.raises(SceneError, match=r"Save as.*IFC"):
        convert.to_glb(tmp_path / "house.pln", tmp_path)


def test_a_wall_cut_by_another_still_has_a_volume() -> None:
    box = trimesh.creation.box((4, 0.2, 3))
    whole = np.array(box.triangles)
    # one side of the box in three triangles: its middle point is on no other face
    a, b, c = whole[0]
    middle = (a + b) / 2
    cut = np.concatenate([whole[1:], [[a, middle, c], [middle, b, c]]])

    def volume(triangles: np.ndarray) -> float | None:
        faces = np.arange(len(triangles) * 3).reshape(-1, 3)
        return solids.volume(triangles.reshape(-1, 3), faces)

    assert volume(cut) == pytest.approx(2.4)
    assert volume(cut[:-1]) is None  # a hole
