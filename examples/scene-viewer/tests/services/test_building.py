"""The sample house, whose sizes are known: see tools/sample_house.py."""

import csv
import math
from pathlib import Path

import numpy as np
import pytest
import trimesh
from scene_viewer.errors import SceneError
from scene_viewer.services import building, convert, quantities
from scene_viewer.services.building import Building, Element

HOUSE = Path(convert.__file__).parents[1] / "data/house.ifc"


@pytest.fixture(scope="module")
def info(tmp_path_factory: pytest.TempPathFactory) -> convert.SceneInfo:
    return convert.to_glb(HOUSE, tmp_path_factory.mktemp("scenes"))


@pytest.fixture
def house(info: convert.SceneInfo) -> Building:
    assert info.building is not None
    return info.building


def _find(house: Building, name: str, storey: str = "Ground floor") -> Element:
    return next(e for e in house.elements if (e.name, e.storey) == (name, storey))


def test_what_the_building_is_made_of(house: Building) -> None:
    assert [s.elevation for s in house.storeys] == [0, 3]
    assert {r.name for r in house.rooms} >= {"Living room", "Kitchen", "Bathroom"}
    kinds = [e.kind for e in house.elements]
    assert (kinds.count("Window"), kinds.count("Door")) == (14, 5)
    assert "OpeningElement" not in kinds
    assert house.site is not None
    assert house.site.latitude == pytest.approx(45.92, abs=0.01)


def test_quantities(house: Building) -> None:
    wall = _find(house, "South wall")
    net = 10.64 * 2.75 - 2 * 2.6 * 2.35 - 1.4 * 1.25  # without its three windows
    assert wall.area == pytest.approx(net, abs=0.01)
    assert wall.volume == pytest.approx(net * 0.36, abs=0.01)
    assert _find(house, "Oak floor, ground").area == pytest.approx(
        10.28 * 7.28, abs=0.01
    )
    slope = math.hypot(4.7, 4.7 * 2.6 / 4) * 12.4
    assert _find(house, "South slope", "First floor").area == pytest.approx(
        slope, abs=0.05
    )
    assert _find(house, "Window 1.40 x 1.25").area == pytest.approx(
        1.4 * 1.25, abs=0.01
    )


def test_each_vertex_knows_its_element(
    info: convert.SceneInfo, house: Building
) -> None:
    scene = trimesh.load(info.path, force="scene")
    owners = np.concatenate(
        [m.vertex_attributes["_ELEMENT"].ravel() for m in scene.geometry.values()]
    )
    assert set(owners.astype(int)) == {e.id for e in house.elements}
    assert len(scene.geometry) < 12  # merged by material


def test_elements_keep_their_number(info: convert.SceneInfo, house: Building) -> None:
    """The .glb stays in the cache while the list of elements is read again."""
    for _ in range(5):
        again = convert.to_glb(HOUSE, Path(info.path).parent)
        assert again.path == info.path
        assert again.building == house


def test_the_shape_of_an_element_is_its_own(
    info: convert.SceneInfo, house: Building
) -> None:
    scene = trimesh.load(info.path, force="scene")
    wall = _find(house, "South wall")
    points = [
        m.vertices[m.vertex_attributes["_ELEMENT"].ravel() == wall.id]
        for m in scene.geometry.values()
    ]
    size = np.ptp(np.concatenate(points), axis=0)
    assert size == pytest.approx([10.64, 2.75, 0.36], abs=0.01)


def test_shapes_face_outwards(info: convert.SceneInfo) -> None:
    """The page paints what a section shows of the inside: a face turned over would be painted too."""
    for mesh in trimesh.load(info.path, force="scene").geometry.values():
        owners = mesh.vertex_attributes["_ELEMENT"].ravel()[mesh.faces[:, 0]]
        for owner in np.unique(owners):
            part = trimesh.Trimesh(
                mesh.vertices, mesh.faces[owners == owner], process=False
            )
            assert part.volume > 0


def test_schedule_adds_up(house: Building, tmp_path: Path) -> None:
    rows = quantities.schedule(house.elements)
    assert sum(r.count for r in rows) == len(house.elements)
    assert sum(r.volume or 0 for r in rows) == pytest.approx(
        sum(e.volume for e in house.elements)
    )
    path = quantities.write_csv(house, tmp_path / "schedule.csv")
    lines = list(csv.reader(path.read_text("utf-8-sig").splitlines()))
    assert lines[0][0] == "Element"
    assert float(lines[-1][2]) == pytest.approx(
        sum(r.area for r in house.rooms), abs=0.01
    )


def _box(x0: float, x1: float, size: float = 1.0) -> trimesh.Trimesh:
    box = trimesh.creation.box(extents=(x1 - x0, size, size))
    box.apply_translation(((x0 + x1) / 2, 50, 50))  # far from the origin
    return box


def test_layers_are_not_counted_twice() -> None:
    wall = trimesh.util.concatenate([_box(0, 0.1), _box(0.1, 0.3), _box(0.3, 0.32)])
    assert quantities.area("Wall", wall.vertices, wall.faces) == pytest.approx(1)
    assert quantities.volume(wall.vertices, wall.faces) == pytest.approx(0.32)
    floor = trimesh.Trimesh(wall.vertices[:, [1, 2, 0]], wall.faces)
    assert quantities.area("Slab", floor.vertices, floor.faces) == pytest.approx(1)


def test_an_open_shape_has_no_volume() -> None:
    box = _box(0, 2)
    assert quantities.volume(box.vertices, box.faces[1:]) is None


def test_properties(house: Building) -> None:
    groups = {
        g.name: g.values
        for g in building.properties(HOUSE, _find(house, "South wall").guid)
    }
    assert groups["Pset_WallCommon"]["ThermalTransmittance"] == "0.18"
    assert groups["Pset_WallCommon"]["LoadBearing"] == "Yes"
    with pytest.raises(SceneError):
        building.properties(HOUSE, "nobody")
