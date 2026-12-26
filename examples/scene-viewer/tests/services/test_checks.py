"""What is to be checked in a small house, whose faults are known."""

import numpy as np
import trimesh
from scene_viewer.services import checks
from scene_viewer.services.building import Element, Issue, Room, Storey
from shapely.geometry import box as rectangle

GROUND = Storey(name="Ground", elevation=0)


def body(
    kind: str, name: str, low: tuple, high: tuple, glass: bool = False
) -> checks.Body:
    mesh = trimesh.creation.box(bounds=[low, high])
    size = np.subtract(high, low)
    element = Element(
        id=0,
        guid=f"{kind} {name} {low}",
        name=name,
        kind=kind,
        storey="Ground",
        material="",
        area=float(size[0] * size[1]),
        volume=None,
    )
    return checks.Body(element, np.array(mesh.vertices), np.array(mesh.faces), glass)


def place(
    name: str, x: float, *, measured: bool = False, height: float = 2.5
) -> checks.Place:
    room = Room(name=name, storey="Ground", area=16, height=height, measured=measured)
    return checks.Place(room, rectangle(x, 0, x + 4, 4))


def found(bodies: list, places: list = []) -> list[tuple[str, str]]:  # noqa: B006
    issues: list[Issue] = checks.find(bodies, places, [GROUND])
    return [(i.problem, i.what) for i in issues]


DOOR = body("Door", "D1", (1, -0.2, 0), (1.9, 0, 2.1))
WINDOW = body("Window", "W1", (2.5, -0.2, 0.9), (3.5, 0, 2.1))


def test_a_good_room_has_nothing_to_check() -> None:
    floor = body("Slab", "S", (0, -1, -0.2), (4, 4, 0))
    assert found([DOOR, WINDOW, floor], [place("Bedroom", 0)]) == []


def test_a_floor_that_covers_the_foot_of_a_door() -> None:
    floor = body("Slab", "S", (0, -1, 0), (4, 4, 0.22))
    ((problem, what),) = found([DOOR, floor])
    assert problem == "Low door"
    assert what == "D1: 1.88 m free, its foot is 0.22 m under the floor"


def test_a_lintel_and_a_narrow_door() -> None:
    beam = body("Beam", "B", (0, -1, 1.9), (4, 1, 2.3))
    narrow = body("Door", "D2", (1, -0.2, 0), (1.6, 0, 2.1))
    assert [p for p, _ in found([narrow, beam])] == ["Low door", "Narrow door"]


def test_the_same_wall_twice_but_not_a_slab_in_the_land() -> None:
    walls = [body("Wall", n, (0, 0, 0), (4, 0.2, 2.8)) for n in "ab"]
    corner = body("Wall", "c", (0, 0, 0), (0.2, 4, 2.8))
    land = body("Slab", "land", (-50, -50, -1), (50, 50, 0))
    slab = body("Slab", "s", (0, 0, -0.2), (4, 4, 0))
    assert found([*walls, corner, land, slab]) == [("In the same place", "a: with b")]


def test_glass_under_the_feet() -> None:
    glass = body("Slab", "S", (0, 0, 2.8), (4, 4, 3), glass=True)
    assert [p for p, _ in found([glass])] == ["Floor of glass"]


def test_rooms() -> None:
    places = [
        place("Bedroom 1", 0),
        place("Bedroom 1", 10),
        place("Room 1", 20, measured=True, height=2),
    ]
    told = found([DOOR, WINDOW], places)
    assert [p for p, _ in told] == [
        "Same name",
        "Room without a door",
        "Room without a window",
        "Same name",
        "Room without a name",
        "Low room",
        "Room without a door",
    ]


def test_a_storey_without_doors_is_said_once() -> None:
    assert [p for p, _ in found([], [place("a", 0), place("b", 10)])] == [
        "Storey without a door"
    ]
