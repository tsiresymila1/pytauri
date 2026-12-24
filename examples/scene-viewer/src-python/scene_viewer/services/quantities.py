"""Areas and volumes, measured on the shapes: what a file declares is often missing or old."""

import csv
from itertools import groupby
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel

from scene_viewer.services.building import Building, Element

Array = NDArray[np.floating]
LEVEL = 0.35  # a face whose normal has more than this upwards is a floor or a roof
ON_THE_SIDE = (
    "Wall",
    "CurtainWall",
    "Window",
    "Door",
    "Plate",
    "Railing",
    "Column",
    "Beam",
    "Member",
)


STEPPED = ("Stair", "StairFlight", "Furniture", "FurnishingElement", "Ramp")
"""Made of several levels that all count."""


class ScheduleRow(BaseModel):
    kind: str
    material: str
    count: int
    area: float
    volume: float | None  # None: not all of its shapes are closed


def signed_volume(vertices: Array, faces: NDArray[np.integer]) -> float:
    """Negative when the faces look inside."""
    a, b, c = (vertices[faces[:, i]] - vertices.mean(0) for i in range(3))
    return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)


def volume(vertices: Array, faces: NDArray[np.integer]) -> float | None:
    """`None` when the shape is not closed: many ceilings and pieces of furniture are not,
    and a number would mean nothing."""
    _, corners = np.unique(vertices.round(5), axis=0, return_inverse=True)
    welded = corners.ravel()[faces]
    edges = np.sort(
        np.vstack([welded[:, [0, 1]], welded[:, [1, 2]], welded[:, [2, 0]]]), axis=1
    )
    edges = edges[edges[:, 0] != edges[:, 1]]
    _, uses = np.unique(edges, axis=0, return_counts=True)
    return abs(signed_volume(vertices, faces)) if (uses % 2 == 0).all() else None


def area(kind: str, vertices: Array, faces: NDArray[np.integer]) -> float:
    """The one that is priced: a side of a wall, the top of a floor, the slopes of a roof."""
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    normals = np.cross(b - a, c - a) / 2
    areas = np.linalg.norm(normals, axis=1)
    solid = areas > 1e-9
    a, normals, areas = a[solid], normals[solid] / areas[solid, None], areas[solid]
    on_the_side = kind in ON_THE_SIDE
    faced = np.abs(normals[:, 2]) <= LEVEL if on_the_side else normals[:, 2] > LEVEL
    if kind in STEPPED:
        return float(areas[faced].sum())
    planes = _planes(a[faced], normals[faced], areas[faced])
    if not planes:
        return 0.0
    # layers have parallel faces, one behind the other: only the largest is a side
    sides = [max(parallel) for parallel in planes.values()]
    return max(sides) if on_the_side else sum(sides)


def _planes(
    points: Array, normals: Array, areas: Array
) -> dict[tuple[float, ...], list[float]]:
    """For each direction, the area of each of its planes."""
    found: dict[tuple[float, ...], dict[float, float]] = {}
    for point, normal, size in zip(points, normals.round(2) + 0.0, areas, strict=True):
        planes = found.setdefault(tuple(normal), {})
        depth = round(float(point @ normal), 2)
        planes[depth] = planes.get(depth, 0.0) + float(size)
    return {direction: list(planes.values()) for direction, planes in found.items()}


def box_side(vertices: Array) -> float:
    """The hole of a window or of a door: its height by its largest width."""
    size = np.ptp(vertices, axis=0)
    flat = vertices[:, :2] - vertices[:, :2].mean(0)
    _, _, axes = np.linalg.svd(
        flat, full_matrices=False
    )  # along the wall, whatever its angle
    return float(size[2] * np.ptp(flat @ axes[0]))


def schedule(elements: list[Element]) -> list[ScheduleRow]:
    def key(e: Element) -> tuple[str, str]:
        return e.kind, e.material

    rows = []
    for (kind, material), group in groupby(sorted(elements, key=key), key):
        same = list(group)
        volumes = [e.volume for e in same]
        whole = None if None in volumes else sum(v for v in volumes if v is not None)
        size = sum(e.area for e in same)
        rows.append(
            ScheduleRow(
                kind=kind, material=material, count=len(same), area=size, volume=whole
            )
        )
    return rows


def write_csv(building: Building, path: Path) -> Path:
    """The schedule then the rooms, in one file that a spreadsheet opens."""
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # the mark is for Excel
        out = csv.writer(f)
        out.writerow(["Element", "Material", "Count", "Area (m2)", "Volume (m3)"])
        for row in schedule(building.elements):
            volume = "" if row.volume is None else f"{row.volume:.3f}"
            out.writerow([row.kind, row.material, row.count, f"{row.area:.2f}", volume])
        out.writerow([])
        out.writerow(["Room", "Storey", "Area (m2)", "Height (m)"])
        for room in building.rooms:
            out.writerow(
                [room.name, room.storey, f"{room.area:.2f}", f"{room.height:.2f}"]
            )
        out.writerow(["Total", "", f"{sum(r.area for r in building.rooms):.2f}", ""])
    return path
