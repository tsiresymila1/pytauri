"""Roofs: flat, with one slope, with two, with four. On the rectangle around the building."""

import math
from typing import Any

from scene_viewer.services import joints
from scene_viewer.services.design import Roof, Storey
from scene_viewer.services.ifc_writer import IfcHouse

Vertex = tuple[float, float, float]
# a box: its four lower corners, then the four upper ones
BOX = [
    (3, 2, 1, 0),
    (4, 5, 6, 7),
    (0, 1, 5, 4),
    (1, 2, 6, 5),
    (2, 3, 7, 6),
    (3, 0, 4, 7),
]


def add(house: IfcHouse, storey: Any, last: Storey, roof: Roof) -> None:
    if roof.kind == "flat":
        return _flat(house, storey, last, roof)
    # ponytail: slopes cover the rectangle around the outline; an L-shaped house needs one
    # roof for each wing, when somebody asks for it
    xs, ys = zip(*last.footprint, strict=True)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    along_x = roof.ridge == "x" if roof.ridge else x1 - x0 >= y1 - y0
    wide, deep = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)

    def place(u: float, v: float, z: float) -> Vertex:
        """u along the ridge, v across it, both from the corner."""
        return (x0 + u, y0 + v, z) if along_x else (x1 - v, y0 + u, z)

    slope = math.tan(math.radians(roof.pitch))
    slopes = {"gable": _gable, "hip": _hip, "shed": _shed}[roof.kind](
        wide, deep, slope, roof.overhang
    )
    for i, corners in enumerate(slopes, 1):
        low = [place(u, v, storey.Elevation + last.height + z) for u, v, z in corners]
        vertices = low + [(x, y, z + roof.thickness) for x, y, z in low]
        name = f"Roof {i}"
        house.mesh("IfcRoof", name, storey, vertices, _prism(len(low)), roof.material)
    if roof.kind != "hip":
        _gables(house, storey, last, place, wide, deep, slope, shed=roof.kind == "shed")


def _prism(count: int) -> list[list[int]]:
    sides = [
        [i, (i + 1) % count, (i + 1) % count + count, i + count] for i in range(count)
    ]
    return [list(range(count))[::-1], [i + count for i in range(count)], *sides]


def _gable(wide: float, deep: float, slope: float, out: float) -> list[list[Vertex]]:
    top, low, half = slope * deep / 2, -slope * out, deep / 2
    return [
        [
            (-out, -out, low),
            (wide + out, -out, low),
            (wide + out, half, top),
            (-out, half, top),
        ],
        [
            (-out, half, top),
            (wide + out, half, top),
            (wide + out, deep + out, low),
            (-out, deep + out, low),
        ],
    ]


def _shed(wide: float, deep: float, slope: float, out: float) -> list[list[Vertex]]:
    low, top = -slope * out, slope * (deep + out)
    return [
        [
            (-out, -out, low),
            (wide + out, -out, low),
            (wide + out, deep + out, top),
            (-out, deep + out, top),
        ]
    ]


def _hip(wide: float, deep: float, slope: float, out: float) -> list[list[Vertex]]:
    half = deep / 2
    top, low = slope * half, -slope * out
    start, end = min(half, wide / 2), max(wide - half, wide / 2)
    a, b = (-out, -out, low), (wide + out, -out, low)
    c, d = (wide + out, deep + out, low), (-out, deep + out, low)
    e, f = (start, half, top), (end, half, top)
    ridge = end - start > 0.01
    return [
        [a, b, f, e] if ridge else [a, b, e],
        [b, c, f],
        [c, d, e, f] if ridge else [c, d, e],
        [d, a, e],
    ]


def _gables(
    house: IfcHouse,
    storey: Any,
    last: Storey,
    place: Any,
    wide: float,
    deep: float,
    slope: float,
    shed: bool,
) -> None:
    """The pieces of wall under the slopes."""
    t = last.outer_thickness
    base = storey.Elevation + last.height

    def wall(name: str, outline: list[tuple[float, float]], u: float) -> None:
        near = [place(u, v, base + z) for v, z in outline]
        vertices = near + [place(u + t, v, base + z) for v, z in outline]
        house.mesh(
            "IfcWall", name, storey, vertices, _prism(len(near)), last.outer_material
        )

    top = slope * deep
    triangle = (
        [(0, 0), (deep, 0), (deep, top)]
        if shed
        else [(0, 0), (deep, 0), (deep / 2, top / 2)]
    )
    wall("Gable 1", triangle, 0)
    wall("Gable 2", triangle, wide - t)
    if shed:
        corners = [
            (t, deep - t, 0),
            (wide - t, deep - t, 0),
            (wide - t, deep, 0),
            (t, deep, 0),
        ]
        low = [place(u, v, base + z) for u, v, z in corners]
        high = [place(u, v, base + slope * v) for u, v, _ in corners]
        house.mesh(
            "IfcWall", "Upper wall", storey, low + high, _prism(4), last.outer_material
        )


def _flat(house: IfcHouse, storey: Any, last: Storey, roof: Roof) -> None:
    outline = joints.counter_clockwise(last.footprint)
    top = last.height + roof.thickness
    wider = joints.inset(outline, -roof.overhang) if roof.overhang else outline
    house.slab(
        "IfcRoof", "Flat roof", storey, wider, roof.thickness, top, roof.material
    )
    if not roof.parapet:
        return
    inner = joints.inset(wider, 0.2)
    for i in range(len(wider)):
        k = (i + 1) % len(wider)
        base = storey.Elevation + top
        low = [(*p, base) for p in (wider[i], wider[k], inner[k], inner[i])]
        vertices = low + [(x, y, z + roof.parapet) for x, y, z in low]
        house.mesh(
            "IfcWall", f"Parapet {i}", storey, vertices, _prism(4), last.outer_material
        )
