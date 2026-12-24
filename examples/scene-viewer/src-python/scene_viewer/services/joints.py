"""Outer walls from an outline, and walls that meet without a gap nor an overlap."""

import math

from scene_viewer.services.design import Opening, Point, Storey, Wall

NEAR = 0.05  # metres: two ends closer than this are meant to be the same point


def outer_walls(storey: Storey) -> list[Wall]:
    """Drawn by their middle line, inside the outline."""
    points = counter_clockwise(storey.footprint)
    middle = inset(points, storey.outer_thickness / 2)
    count = len(points)
    if any(o.side >= count for o in storey.openings):
        raise ValueError(f"{storey.name}: this outline has sides 0 to {count - 1}")
    walls = []
    for i in range(count):
        holes = [
            Opening(**o.model_dump(exclude={"side"}, exclude_unset=True))
            for o in storey.openings
            if o.side == i
        ]
        for hole in holes:
            # it is given from the corner of the outline; the middle line starts later
            hole.at -= math.dist(
                points[i], _project(middle[i], points[i], points[i - count + 1])
            )
        walls.append(
            Wall(
                start=middle[i],
                end=middle[(i + 1) % count],
                thickness=storey.outer_thickness,
                material=storey.outer_material,
                name=f"Outer wall {i}",
                openings=[],
            )
        )
        walls[-1].openings = holes
    return walls


def counter_clockwise(points: list[Point]) -> list[Point]:
    twice = sum(
        a[0] * b[1] - b[0] * a[1]
        for a, b in zip(points, points[1:] + points[:1], strict=True)
    )
    if abs(twice) < 1e-6:
        raise ValueError("this outline has no area")
    return points if twice > 0 else points[::-1]


def inset(points: list[Point], distance: float) -> list[Point]:
    """The same outline, further inside. `points` go counter-clockwise."""
    found = []
    for i, here in enumerate(points):
        before, after = points[i - 1], points[(i + 1) % len(points)]
        (ax, ay), (bx, by) = _along(before, here), _along(here, after)
        # the inside is on the left; both lines are moved, and meet at the new corner
        cross = ax * by - ay * bx
        if abs(cross) < 1e-9:  # straight on
            found.append((here[0] - ay * distance, here[1] + ax * distance))
            continue
        reach = distance / cross
        found.append((here[0] + (bx - ax) * reach, here[1] + (by - ay) * reach))
    return found


def joined(walls: list[Wall]) -> list[tuple[Wall, Point, Point, float]]:
    """Each wall with its real ends, and how much was added at its start: at a corner the
    first wall goes through and the other one stops against it."""
    found = []
    for i, wall in enumerate(walls):
        x, y = _along(wall.start, wall.end)
        add_start = _more(walls, i, wall.start)
        add_end = _more(walls, i, wall.end)
        start = (wall.start[0] - x * add_start, wall.start[1] - y * add_start)
        end = (wall.end[0] + x * add_end, wall.end[1] + y * add_end)
        if math.dist(start, end) < 0.02:
            raise ValueError(f"{wall.name or 'a wall'} is too short")
        found.append((wall, start, end, add_start))
    return found


def uncovered(below: list[Point], above: list[Point]) -> bool:
    """Is a part of the lower outline outside of the upper one?"""
    xs, ys = zip(*below, strict=True)
    step = 0.25  # metres: a smaller strip is only a wall that is thinner above
    across = range(1, int((max(xs) - min(xs)) / step))
    along = range(1, int((max(ys) - min(ys)) / step))
    spots = ((min(xs) + i * step, min(ys) + k * step) for i in across for k in along)
    return any(_inside(p, below) and not _inside(p, above) for p in spots)


def _inside(point: Point, outline: list[Point]) -> bool:
    x, y = point
    odd = False
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1], strict=True):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            odd = not odd
    return odd


def _more(walls: list[Wall], index: int, end: Point) -> float:
    """What to add to the end of a wall, negative to take away."""
    mine = walls[index]
    for i, other in enumerate(walls):
        if i == index or _parallel(mine, other):
            continue
        half = other.thickness / 2
        if min(math.dist(end, other.start), math.dist(end, other.end)) < NEAR:
            return half if index < i else -half
        if _on(end, other):
            return -half  # it stops against the side of the other one
    return 0.0


def _on(point: Point, wall: Wall) -> bool:
    near = _project(point, wall.start, wall.end)
    return math.dist(point, near) < max(NEAR, wall.thickness / 2) and _between(
        near, wall.start, wall.end
    )


def _between(point: Point, a: Point, b: Point) -> bool:
    return math.dist(a, point) + math.dist(point, b) < math.dist(a, b) + 1e-6


def _project(point: Point, a: Point, b: Point) -> Point:
    x, y = _along(a, b)
    t = (point[0] - a[0]) * x + (point[1] - a[1]) * y
    return (a[0] + x * t, a[1] + y * t)


def _along(a: Point, b: Point) -> Point:
    length = math.dist(a, b)
    if length < 1e-6:
        raise ValueError("two points of a wall or of an outline are the same")
    return ((b[0] - a[0]) / length, (b[1] - a[1]) / length)


def _parallel(a: Wall, b: Wall) -> bool:
    (ax, ay), (bx, by) = _along(a.start, a.end), _along(b.start, b.end)
    return abs(ax * by - ay * bx) < 0.05
