"""Buildings made from a description: measured back from the IFC file."""

from pathlib import Path
from typing import Any

import pytest
from scene_viewer.agent.workshop import Workshop
from scene_viewer.errors import SceneError
from scene_viewer.services import convert
from scene_viewer.services.building import Building

SQUARE = [[0, 0], [10, 0], [10, 8], [0, 8]]


def _design(**storey: Any) -> dict[str, Any]:
    return {
        "name": "Test",
        "storeys": [{"name": "Ground", "footprint": SQUARE, **storey}],
    }


@pytest.fixture
def workshop(tmp_path: Path) -> Workshop:
    return Workshop(tmp_path / "designs")


def _open(file: Path) -> Building:
    building = convert.to_glb(file, file.parent / "cache").building
    assert building is not None
    return building


def test_walls_meet_without_overlap(workshop: Workshop) -> None:
    """The volume of the outer walls is that of the ring between two rectangles."""
    building = _open(workshop.make({**_design(outer_thickness=0.3), "roof": None}))
    walls = [e for e in building.elements if e.kind == "Wall"]
    assert sum(w.volume or 0 for w in walls) == pytest.approx(
        (80 - 9.4 * 7.4) * 3, abs=0.01
    )


def test_openings_are_measured_from_the_corner(workshop: Workshop) -> None:
    window = {"side": 0, "at": 2, "width": 3, "height": 2, "sill": 0}
    inner = {
        "start": [5, 0.15],
        "end": [5, 7.85],
        "openings": [{"kind": "door", "at": 1}],
    }
    building = _open(workshop.make(_design(openings=[window], walls=[inner])))
    south = next(e for e in building.elements if e.name == "Outer wall 0")
    assert south.area == pytest.approx(10 * 3 - 6)
    assert {e.kind for e in building.elements} >= {"Window", "Door", "Roof", "Slab"}


def test_a_smaller_storey_leaves_a_roof(workshop: Workshop) -> None:
    design = _design(stairs=[{"start": [1, 1]}])
    small = {"name": "First", "footprint": [[0, 0], [6, 0], [6, 8], [0, 8]]}
    design["storeys"].append(small)
    building = _open(workshop.make({**design, "roof": {"kind": "flat"}}))
    areas = {e.name: e.area for e in building.elements if e.kind in ("Roof", "Slab")}
    assert areas["Roof over Ground"] == pytest.approx(32)
    assert 44 < areas["Slab, First"] < 48  # a hole over the stair
    assert [s.elevation for s in building.storeys] == [0, 3]


@pytest.mark.parametrize("kind", ["gable", "hip", "shed", "flat"])
def test_roofs_are_closed(workshop: Workshop, kind: str) -> None:
    building = _open(workshop.make({**_design(), "roof": {"kind": kind}}))
    roofs = [e for e in building.elements if e.kind == "Roof"]
    assert roofs
    assert all(e.volume for e in roofs)


def test_a_change_keeps_the_same_elements(workshop: Workshop) -> None:
    """What was painted or hidden by the user is found again."""
    file = workshop.make(_design())
    before = {e.guid for e in _open(file).elements}
    path = "storeys/0/openings/-"
    again = workshop.change(str(file), [{"path": path, "value": {"side": 1, "at": 2}}])
    assert again == file
    after = {e.guid for e in _open(again).elements}
    assert before < after
    workshop.change(str(file), [{"path": "storeys/0/openings/0"}])
    assert {e.guid for e in _open(file).elements} == before


@pytest.mark.parametrize(
    ("storey", "said"),
    [
        ({"openings": [{"side": 9, "at": 1}]}, "sides 0 to 3"),
        ({"openings": [{"side": 0, "at": 9.5}]}, "does not fit"),
        ({"openings": [{"side": 0, "at": 1}, {"side": 0, "at": 1.5}]}, "overlap"),
        ({"openings": [{"side": 0, "at": 1, "height": 9}]}, "higher than the wall"),
        ({"outer_material": "Moon dust"}, "give a colour"),
        ({"hight": 3}, "storeys/0/hight"),
    ],
)
def test_what_cannot_be_made_is_explained(
    workshop: Workshop, storey: dict[str, Any], said: str
) -> None:
    with pytest.raises(SceneError, match=said):
        workshop.make(_design(**storey))


def test_only_designs_made_here_can_be_changed(
    workshop: Workshop, tmp_path: Path
) -> None:
    with pytest.raises(SceneError, match="not made here"):
        workshop.read(str(tmp_path / "house.ifc"))
    file = workshop.make(_design())
    with pytest.raises(SceneError, match="nothing at"):
        workshop.change(str(file), [{"path": "storeys/7/name", "value": "x"}])
