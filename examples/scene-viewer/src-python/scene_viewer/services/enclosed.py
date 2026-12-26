"""The rooms of a building whose file does not list them: what its walls enclose.

On each storey the walls are drawn from above with their openings filled, as an architect
measures: from wall to wall, without the thickness of the walls, columns taken away. Names
written on the plan name them. Where two names are not separated by a wall, the narrowest
passage between them is the limit; a name on a slab outside is a balcony or a terrace.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np
import shapely
import shapely.ops
from numpy.typing import NDArray
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry

Array = NDArray[np.floating]
CUT = 1.2  # metres over the floor: what crosses this height stops somebody
SMALL = 1.0  # m2: a shaft, a hollow in a wall
SAME_LEVEL = 0.4  # metres: a balcony is a step lower
NARROW = 0.5  # metres: nobody lives in a gap between two walls
WIDEST = 4.5  # metres: a passage between two rooms, not a room in two
ACROSS = 2.5  # the same, when it is not in line with a wall
PIECE = 3.0  # m2: what a name may be alone in
APART = 3.6  # metres between two lamps
BELOW = 0.25  # metres from the ceiling
HIGHEST = 3.2  # metres: over a stair, a lamp hangs lower than the ceiling
GAP = 0.03  # metres: walls that nearly touch
ABOVE = ("Slab", "Roof", "Covering", "Beam", "Stair", "StairFlight")
OPEN = re.compile(r"balcon|terr?ass?e|terrace|v[ée]randah?|loggia|patio", re.I)
WALL = 0.5  # metres: the half of a thick one
CLOSING = ("Wall", "CurtainWall", "Column", "Window", "Door", "Plate", "Member")


@dataclass
class Solid:
    kind: str
    vertices: Array  # z up
    faces: NDArray[np.integer]


@dataclass
class Label:
    """A text on the plan."""

    text: str
    storey: int  # its place in the floors
    x: float
    y: float


@dataclass
class Space:
    name: str  # "" when nothing is written there
    storey: str
    outside: bool
    shape: Polygon  # x, y
    area: float  # m2
    perimeter: float
    length: float  # of the smallest rectangle around it
    width: float
    height: float  # to what is above its middle
    at: tuple[float, float, float]
    lights: list[tuple[float, float, float]]


def spaces(
    solids: Sequence[Solid],
    openings: Iterable[Array],
    floors: Sequence[tuple[str, float]],
    labels: Sequence[Label] = (),
) -> list[Space]:
    """`openings`: the points of each hole in a wall. `floors`: names and elevations."""
    walls = [s for s in solids if s.kind in CLOSING]
    outlines = [_outline(s) for s in walls]
    heights = [(s.vertices[:, 2].min(), s.vertices[:, 2].max()) for s in walls]
    # a hole may stick out of its wall: only the part inside the wall fills it
    holes = [(o[:, 2].min(), o[:, 2].max(), _hull(o)) for o in openings]
    found = []
    for i, (name, floor) in enumerate(floors):
        level = floor + CUT
        above = floors[i + 1][1] if i + 1 < len(floors) else np.inf
        if above - floor < CUT:
            continue  # a roof, a step
        here = [k for k, (low, high) in enumerate(heights) if low < level < high]
        if not here:
            continue
        closed: list[BaseGeometry] = [outlines[k] for k in here]
        whole = shapely.unary_union(
            [shapely.convex_hull(outlines[k]) for k in here if walls[k].kind == "Wall"]
        )
        closed += [
            hole.intersection(whole)
            for low, high, hole in holes
            if low < level + 1 and high > floor + 0.1
        ]
        walled = shapely.unary_union(closed)
        inside = _inside(walled)
        written = _settled([t for t in labels if t.storey == i], inside, walled)
        for room in inside:
            names = [t for t in written if room.contains(shapely.Point(t.x, t.y))]
            if not names and _has_stairs(room, floor, solids):
                names = [Label("Stairs", i, *_middle(room))]
            for shape, called in _parted(room, names):
                found.append(space(called, name, floor, shape, solids))
        taken = shapely.unary_union([walled, *inside])
        for shape, called in _open_air(solids, floor, taken, written):
            found.append(space(called, name, floor, shape, solids, outside=True))
    return found


def _settled(
    labels: Sequence[Label], rooms: Sequence[Polygon], walls: BaseGeometry
) -> list[Label]:
    """A text that is written over a wall belongs to the nearest room without a name."""
    points = [shapely.Point(t.x, t.y) for t in labels]
    alone = [r for r in rooms if not any(r.contains(p) for p in points)]
    settled = []
    for label, point in zip(labels, points, strict=True):
        near = min(alone, key=point.distance, default=None)
        if near and walls.intersects(point) and near.distance(point) < WALL:
            alone.remove(near)
            settled.append(Label(label.text, label.storey, *_middle(near)))
        else:
            settled.append(label)
    return settled


def _has_stairs(room: Polygon, floor: float, solids: Sequence[Solid]) -> bool:
    for solid in solids:
        if solid.kind not in ("Stair", "StairFlight"):
            continue
        low, high = solid.vertices.min(0), solid.vertices.max(0)
        middle = shapely.Point((low + high)[:2] / 2)
        if low[2] < floor + CUT < high[2] and room.contains(middle):
            return True
    return False


def _middle(shape: Polygon) -> tuple[float, float]:
    """As far as possible from the walls."""
    x, y = shapely.maximum_inscribed_circle(shape).coords[0][:2]
    return float(x), float(y)


def _parted(room: Polygon, names: Sequence[Label]) -> list[tuple[Polygon, str]]:
    """Cut at the narrowest passages, until each part has one name."""
    if len(names) > 1:
        for line in _passages(room):
            parts = [
                p for p in shapely.ops.split(room, line).geoms if p.area > SMALL / 10
            ]
            if len(parts) != 2 or min(p.area for p in parts) < PIECE:
                continue
            sides = [
                [t for t in names if p.covers(shapely.Point(t.x, t.y))] for p in parts
            ]
            if all(sides):
                return [
                    piece
                    for part, own in zip(parts, sides, strict=True)
                    for piece in _parted(part, own)
                ]
    return [(room, ", ".join(dict.fromkeys(t.text for t in names)))]


def _passages(room: Polygon) -> list[LineString]:
    """From each corner that comes into the room, to the others and straight to the walls
    in front of it. The shortest first."""
    outline = shapely.simplify(room, 0.02)
    corners = []
    edge = outline.exterior
    for ring in (edge, *outline.interiors):
        points = np.array(ring.coords)[:-1]
        turn = 1 if ring.is_ccw == (ring is edge) else -1
        for i, point in enumerate(points):
            into, out = point - points[i - 1], points[(i + 1) % len(points)] - point
            if turn * (into[0] * out[1] - into[1] * out[0]) < -1e-6:
                corners.append((point, into, out))
    lines = []
    around = room.buffer(0.02)
    for i, (a, into, out) in enumerate(corners):
        ends = [b for b, _, _ in corners[i + 1 :]]
        others = len(ends)
        for way in (into, -out):  # the wall goes on, straight
            far = a + way / np.linalg.norm(way) * WIDEST
            first = a + way / np.linalg.norm(way) * 0.05
            hit = LineString([first, far]).intersection(room.boundary)
            if not hit.is_empty:
                near = shapely.ops.nearest_points(shapely.Point(first), hit)[1]
                ends.append(np.array(near.coords[0]))
        for k, b in enumerate(ends):
            size = np.linalg.norm(b - a)
            line = LineString([a, b])
            straight = k >= others  # not across the room, from corner to corner
            most = WIDEST if straight else ACROSS
            if 0.3 < size < most and around.covers(line):
                more = (b - a) / size * 0.03  # it must reach both walls
                lines.append(LineString([a - more, b + more]))
    return sorted(lines, key=lambda line: line.length)


def _open_air(
    solids: Sequence[Solid], floor: float, taken: BaseGeometry, labels: Sequence[Label]
) -> list[tuple[Polygon, str]]:
    """What is left of the slabs around, where something is written."""
    slabs = [
        _outline(s)
        for s in solids
        if s.kind == "Slab" and abs(s.vertices[:, 2].max() - floor) < SAME_LEVEL
    ]
    # the land may be a slab too
    most = shapely.convex_hull(taken).area
    slabs = [s for s in slabs if s.area < most * 1.5]
    left = shapely.difference(shapely.unary_union(slabs), taken.buffer(GAP))
    left = left.buffer(-NARROW / 2).buffer(NARROW / 2, join_style="mitre")
    found = []
    for part in shapely.get_parts(left):
        names = [t for t in labels if part.contains(shapely.Point(t.x, t.y))]
        if names and part.area >= SMALL:
            found += _parted(part, names)
    return found


def _inside(walls: BaseGeometry) -> list[Polygon]:
    closed = walls.buffer(GAP, join_style="mitre").buffer(-GAP, join_style="mitre")
    rooms = []
    for part in shapely.get_parts(closed):
        if isinstance(part, Polygon):
            rooms += [Polygon(ring) for ring in part.interiors]
    # what stands alone in a room is a hole in it, and may enclose others
    free = [shapely.difference(room, closed) for room in rooms]
    parts = [p for room in free for p in shapely.get_parts(room)]
    unique: list[Polygon] = []
    for part in sorted(parts, key=lambda p: p.area):
        if not any(part.contains(u.representative_point()) for u in unique):
            unique.append(part)
    return [p for p in unique if p.area >= SMALL and not p.buffer(-NARROW / 2).is_empty]


def space(
    name: str,
    storey: str,
    floor: float,
    shape: Polygon,
    solids: Sequence[Solid],
    outside: bool = False,
) -> Space:
    with np.errstate(all="ignore"):  # shapely divides by zero, without harm
        box = shapely.minimum_rotated_rectangle(shape)
    corners = np.array(box.exterior.coords)
    sides = np.linalg.norm(np.diff(corners[:3], axis=0), axis=1)
    middle = np.array(_middle(shape))
    height = _ceiling(middle, floor, solids)
    lights = []
    for point in _spread(shape, corners, sides):
        above = _ceiling(point, floor, solids) if solids else HIGHEST
        if above:  # nothing hangs from the sky
            hung = floor + min(above, HIGHEST) - BELOW
            lights.append((float(point[0]), float(point[1]), hung))
    return Space(
        name=name,
        storey=storey,
        outside=outside or bool(OPEN.search(name)),
        shape=shape,
        area=shape.area,
        perimeter=shape.exterior.length,
        length=float(sides.max()),
        width=float(sides.min()),
        height=height,
        lights=lights,
        at=(float(middle[0]), float(middle[1]), floor),
    )


def _spread(shape: Polygon, corners: Array, sides: Array) -> list[Array]:
    """Lamps in rows along the room, away from its walls."""
    along, across = corners[1] - corners[0], corners[2] - corners[1]
    rows = [max(1, round(float(side) / APART)) for side in sides]
    away = shape.buffer(-min(0.5, float(sides.min()) * 0.35))
    points = [
        corners[0] + along * (i + 0.5) / rows[0] + across * (k + 0.5) / rows[1]
        for i in range(rows[0])
        for k in range(rows[1])
    ]
    inside = [p for p in points if away.contains(shapely.Point(p))]
    return inside or [np.array(_middle(shape))]


def space_of(solid: Solid, height: float) -> Space | None:
    """The measures of a room that is in the file, from its shape."""
    outline = _outline(solid)
    shapes = [p for p in shapely.get_parts(outline) if isinstance(p, Polygon)]
    if not shapes:
        return None
    floor = float(solid.vertices[:, 2].min())
    found = space("", "", floor, max(shapes, key=lambda p: p.area), [])
    hung = floor + min(height, HIGHEST) - BELOW
    found.lights = [(x, y, hung) for x, y, _ in found.lights]
    return found


def _ceiling(point: Array, floor: float, solids: Sequence[Solid]) -> float:
    """From the floor to the first thing above: 0 when there is only the sky."""
    best = np.inf
    for solid in solids:
        low, high = solid.vertices.min(0), solid.vertices.max(0)
        if (
            solid.kind not in ABOVE
            or high[2] < floor + CUT
            or (point < low[:2]).any()
            or (point > high[:2]).any()
        ):
            continue
        z = crossings(point, solid.vertices, solid.faces)
        above = z[z > floor + CUT]
        if len(above):
            best = min(best, float(above.min()))
    return 0.0 if np.isinf(best) else best - floor


def crossings(point: Array, vertices: Array, faces: NDArray[np.integer]) -> Array:
    """At which heights the vertical line at this point goes through the shape."""
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    ab, ac, ap = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], point - a[:, :2]
    size = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    flat = np.abs(size) > 1e-9
    size = np.where(flat, size, 1)
    u = (ap[:, 0] * ac[:, 1] - ap[:, 1] * ac[:, 0]) / size
    v = (ab[:, 0] * ap[:, 1] - ab[:, 1] * ap[:, 0]) / size
    hit = flat & (u >= 0) & (v >= 0) & (u + v <= 1)
    return (a[:, 2] + u * (b - a)[:, 2] + v * (c - a)[:, 2])[hit]


def _outline(solid: Solid) -> BaseGeometry:
    return outline(solid.vertices, solid.faces)


def outline(vertices: Array, faces: NDArray[np.integer]) -> BaseGeometry:
    """Seen from above."""
    triangles = shapely.polygons(vertices[faces][:, :, :2])
    return shapely.unary_union(triangles[shapely.area(triangles) > 1e-9])


def _hull(points: Array) -> BaseGeometry:
    return shapely.convex_hull(shapely.multipoints(points[:, :2]))
