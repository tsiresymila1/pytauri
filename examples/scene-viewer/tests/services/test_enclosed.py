"""Rooms between walls: a house of 10 x 6 m outside, walls of 0.2 m."""

from pathlib import Path

import numpy as np
import pytest
import trimesh
from scene_viewer.services import notes
from scene_viewer.services.enclosed import Label, Solid, Space, spaces

FLOORS = [("Ground", 0.0), ("Roof", 3.0)]


def box(kind: str, x: tuple, y: tuple, z: tuple = (0.0, 2.8)) -> Solid:
    low, high = np.array([x[0], y[0], z[0]]), np.array([x[1], y[1], z[1]])
    mesh = trimesh.creation.box(bounds=[low, high])
    return Solid(kind, np.array(mesh.vertices), np.array(mesh.faces))


HOUSE = [
    box("Wall", (0, 10), (0, 0.2)),
    box("Wall", (0, 10), (5.8, 6)),
    box("Wall", (0, 0.2), (0, 6)),
    box("Wall", (9.8, 10), (0, 6)),
    box("Slab", (0, 10), (-2, 6), (-0.2, 0)),  # 2 m of it are a balcony
    box("Slab", (0, 10), (0, 6), (2.5, 2.8)),
]
# between two rooms, with a way of 1 m
PARTING = [box("Wall", (4, 4.2), (0, 3)), box("Wall", (4, 4.2), (4, 6))]
LINTEL = box("Wall", (4, 4.2), (3, 4), (2.1, 2.8))


def by_name(found: list[Space]) -> dict[str, float]:
    return {s.name: round(s.area, 2) for s in found}


def test_one_room_from_wall_to_wall() -> None:
    (room,) = spaces(HOUSE, [], FLOORS)
    assert room.area == pytest.approx(9.6 * 5.6)
    assert (room.length, room.width) == pytest.approx((9.6, 5.6))
    assert room.perimeter == pytest.approx(30.4)
    assert room.height == pytest.approx(2.5)
    assert room.at[2] == 0


def test_a_door_closes_a_room() -> None:
    # the hole sticks out of the wall: only the wall is filled
    hole = box("OpeningElement", (3.5, 4.7), (3, 4), (0, 2.1)).vertices
    wall = trimesh.util.concatenate(
        [trimesh.Trimesh(s.vertices, s.faces) for s in [*PARTING, LINTEL]]
    )
    holed = Solid("Wall", np.array(wall.vertices), np.array(wall.faces))
    for openings in ([], [hole]):  # its lintel is enough, seen from above
        found = spaces([*HOUSE, holed], openings, FLOORS)
        areas = sorted(s.area for s in found)
        assert areas == pytest.approx([3.8 * 5.6, 5.6 * 5.6])


def test_names_part_an_open_space_at_its_narrowest() -> None:
    names = [Label("KITCHEN", 0, 2, 3), Label("LIVING", 0, 7, 3)]
    found = by_name(spaces([*HOUSE, *PARTING], [], FLOORS, names))
    assert set(found) == {"KITCHEN", "LIVING"}
    assert sum(found.values()) == pytest.approx(9.6 * 5.6 - 0.2 * 4.6, abs=0.02)
    assert found["KITCHEN"] == pytest.approx(3.8 * 5.6, abs=0.25)


def test_a_column_is_taken_away_and_a_shaft_is_not_a_room() -> None:
    column = box("Column", (5, 5.5), (3, 3.5))
    (room,) = spaces([*HOUSE, column], [], FLOORS)
    assert room.area == pytest.approx(9.6 * 5.6 - 0.25)


def test_a_balcony_is_outside() -> None:
    names = [Label("BALCONY", 0, 5, -1), Label("ROOM", 0, 5, 3)]
    found = spaces(HOUSE, [], FLOORS, names)
    outside = {s.name: s.outside for s in found}
    assert outside == {"BALCONY": True, "ROOM": False}
    assert by_name(found)["BALCONY"] == pytest.approx(20, abs=0.5)


def test_a_name_over_a_wall_and_stairs() -> None:
    parting = box("Wall", (4, 4.2), (0, 6))
    stairs = box("Stair", (7, 9), (2, 3))
    found = spaces([*HOUSE, parting, stairs], [], FLOORS, [Label("BED", 0, 4.05, 3)])
    assert set(by_name(found)) == {"BED", "Stairs"}


def test_open_walls_enclose_nothing() -> None:
    assert not spaces(HOUSE[:3], [], FLOORS)


def test_notes_go_with_the_file(tmp_path: Path) -> None:
    walls = Path(__file__).parent / "walls.ifc"
    file = tmp_path / "a.ifc"
    file.write_bytes(walls.read_bytes())
    assert notes.read(file) == []
    note = notes.Note(text="Été */ 'x'", floor=0, x=1, y=2)
    notes.write(file, [note])
    assert notes.read(file) == [note]
    import ifcopenshell  # noqa: PLC0415

    assert len(ifcopenshell.open(str(file)).by_type("IfcWall")) == 3


def test_lamps_follow_the_size_of_a_room() -> None:
    (room,) = spaces(HOUSE, [], FLOORS)
    assert len(room.lights) == 6  # 9.6 by 5.6 m: three by two
    assert all(z == pytest.approx(2.25) for _, _, z in room.lights)
    outside = spaces(HOUSE, [], FLOORS, [Label("BALCONY", 0, 5, -1)])
    assert not next(s for s in outside if s.outside).lights  # only the sky above
