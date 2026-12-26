"""What an architect should look at in a building: doors that are too low, rooms without a
door, elements that are there twice... Measured on the shapes, nothing is changed.

These are questions, not verdicts, and no building code is applied.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from itertools import combinations
from typing import NamedTuple

import numpy as np
import shapely
from numpy.typing import NDArray
from shapely.geometry import Point, Polygon

from scene_viewer.services import enclosed
from scene_viewer.services.building import Element, Issue, Room, Storey

Array = NDArray[np.floating]
LOW_DOOR = 2.0  # metres, free, from the floor to what is above
NARROW_DOOR = 0.7
LOW_ROOM = 2.2
CLOSED = ("Wall", "Slab", "Covering", "Roof", "Beam", "Footing")  # what a head meets
TWICE = 0.8  # of it is in the other
TWICE_OF = ("Wall", "Slab", "Column", "Beam", "Door", "Window", "Roof")
LARGE = 1.0  # m2: a slab of glass that is smaller is a lamp or a detail
NEAR = 0.45  # metres from a room to the middle of a door in its wall
LIVED_IN = re.compile(
    r"^ch(a|\b|\d)|chambre|bed|salon|\bsal\b|s[ée]jour|living|cuisin|kitchen|bureau|office",
    re.IGNORECASE,
)


class Body(NamedTuple):
    element: Element
    vertices: Array  # z up
    faces: NDArray[np.integer]
    glass: bool  # all of it

    @property
    def low(self) -> Array:
        return self.vertices.min(0)

    @property
    def high(self) -> Array:
        return self.vertices.max(0)


class Place(NamedTuple):
    room: Room
    shape: Polygon


def find(
    bodies: Sequence[Body], places: Sequence[Place], storeys: Sequence[Storey]
) -> list[Issue]:
    return [
        *_doors(bodies),
        *_twice(bodies),
        *_glass(bodies),
        *_rooms(bodies, places, storeys),
    ]


def _of(body: Body, problem: str, what: str) -> Issue:
    x, y, _ = (body.low + body.high) / 2
    element = body.element
    return Issue(
        problem=problem,
        what=f"{element.name}: {what}",
        storey=element.storey,
        guids=[element.guid],
        at=(float(x), float(y), float(body.low[2])),
    )


def _doors(bodies: Sequence[Body]) -> list[Issue]:
    around = [b for b in bodies if b.element.kind in CLOSED]
    found = []
    for door in bodies:
        if door.element.kind != "Door":
            continue
        floor, top = _free(door, around)
        if round(top - floor, 2) < LOW_DOOR:
            what = f"{top - floor:.2f} m free"
            if (buried := floor - door.low[2]) > 0.02:
                what += f", its foot is {buried:.2f} m under the floor"
            found.append(_of(door, "Low door", what))
        flat = door.vertices[:, :2]
        wide = float(max(_sides(flat)))
        if wide < NARROW_DOOR:
            found.append(_of(door, "Narrow door", f"{wide:.2f} m with its frame"))
    return found


def _free(door: Body, around: Sequence[Body]) -> tuple[float, float]:
    """In the middle of the door, from what is under the feet to what is over the head."""
    low, high = float(door.low[2]), float(door.high[2])
    middle = (door.low[:2] + door.high[:2]) / 2
    floor, top = low, high
    for body in around:
        for z in enclosed.crossings(middle, body.vertices, body.faces):
            if low < z < low + 1:
                floor = max(floor, float(z))
            elif low + 1 <= z < high:
                top = min(top, float(z))
    return floor, top


def _twice(bodies: Sequence[Body]) -> list[Issue]:
    kinds = defaultdict(list)
    for body in bodies:
        if body.element.kind in TWICE_OF:
            kinds[body.element.kind].append(body)
    found = []
    for same in kinds.values():
        outlines = {id(b): enclosed.outline(b.vertices, b.faces) for b in same}
        for a, b in combinations(same, 2):
            shared = np.minimum(a.high, b.high) - np.maximum(a.low, b.low)
            if (shared <= 0).any():
                continue
            one, two = outlines[id(a)], outlines[id(b)]
            sizes = (
                one.area * np.ptp(a.vertices, 0)[2],
                two.area * np.ptp(b.vertices, 0)[2],
            )
            # a slab may well lie in the land, that is a slab too
            size = max(sizes) if a.element.kind == "Slab" else min(sizes)
            if one.intersection(two).area * shared[2] < TWICE * size:
                continue
            issue = _of(a, "In the same place", f"with {b.element.name}")
            issue.guids.append(b.element.guid)
            found.append(issue)
    return found


def _glass(bodies: Sequence[Body]) -> list[Issue]:
    return [
        _of(b, "Floor of glass", f"{b.element.area:.0f} m², one sees through it")
        for b in bodies
        if b.element.kind == "Slab" and b.glass and b.element.area > LARGE
    ]


def _rooms(
    bodies: Sequence[Body], places: Sequence[Place], storeys: Sequence[Storey]
) -> list[Issue]:
    levels = {s.name: s.elevation for s in storeys}
    found = []
    for storey, level in levels.items():
        here = [p for p in places if p.room.storey == storey and not p.room.outside]
        if not here:
            continue
        holes = {
            kind: [
                b
                for b in bodies
                if b.element.kind in kinds and -0.6 < b.low[2] - level < most
            ]
            for kind, kinds, most in (
                ("door", ("Door",), 1.0),
                ("window", ("Window", "CurtainWall"), 2.2),
            )
        }
        if not holes["door"]:
            what = f"{len(here)} closed spaces, and no door: foundations?"
            at = here[0].room.at
            found.append(
                Issue(problem="Storey without a door", what=what, storey=storey, at=at)
            )
            continue
        names = Counter(p.room.name for p in here)
        for place in here:
            room = place.room
            told = _of_room(place, here, holes)
            if names[room.name] > 1 and re.search(r"\d", room.name):
                told.append(("Same name", f"{names[room.name]} rooms have it"))
            found += [
                Issue(
                    problem=problem,
                    what=f"{room.name}: {what}",
                    storey=storey,
                    at=room.at,
                )
                for problem, what in told
            ]
    return found


def _of_room(
    place: Place, others: Sequence[Place], holes: dict[str, list[Body]]
) -> list[tuple[str, str]]:
    room, shape = place
    told = []
    if room.measured and re.fullmatch(r"Room \d+", room.name):
        told.append(("Room without a name", f"{room.area:.1f} m²"))
    if 0 < room.height < LOW_ROOM:
        told.append(("Low room", f"{room.height:.2f} m high"))
    open_to = any(p is not place and p.shape.distance(shape) < 0.05 for p in others)
    if not open_to and not _beside(shape, holes["door"]):
        told.append(("Room without a door", f"{room.area:.1f} m²"))
    if (
        LIVED_IN.search(room.name)
        and not open_to
        and not _beside(shape, holes["window"])
        and not any(b.element.area > 3 for b in _beside(shape, holes["door"]))
    ):
        told.append(("Room without a window", f"{room.area:.1f} m²"))
    return told


def _beside(shape: Polygon, holes: Sequence[Body]) -> list[Body]:
    near = shape.buffer(NEAR)
    return [b for b in holes if near.contains(Point((b.low + b.high)[:2] / 2))]


def _sides(points: Array) -> tuple[float, float]:
    with np.errstate(all="ignore"):  # shapely divides by zero, without harm
        box = shapely.minimum_rotated_rectangle(shapely.multipoints(points))
    corners = shapely.get_coordinates(box)
    a, b = np.linalg.norm(np.diff(corners[:3], axis=0), axis=1)
    return float(a), float(b)
