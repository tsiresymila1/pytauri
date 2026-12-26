"""The colours of the sides of a wall. ArchiCAD writes one for the whole wall in an IFC file,
the one of its material, as soon as its sides differ: they are asked to it, and kept with the
file as `notes` are."""

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, TypeAdapter

from scene_viewer.services import notes
from scene_viewer.services.merged import Surface

START = b"/* scene-viewer sides: "
FACING = 0.7  # of a normal: what faces less than this along the thickness is an end
MIDDLE = 0.01  # metres
REFERENCE, OPPOSITE, END = range(3)


class Paint(BaseModel):
    name: str
    color: tuple[float, float, float]
    alpha: float = 1

    @property
    def surface(self) -> Surface:
        return Surface(self.name, self.color, self.alpha)


class Wall(BaseModel):
    guid: str  # as in the IFC file
    start: tuple[float, float]  # of its reference line
    end: tuple[float, float]
    paints: tuple[Paint, Paint, Paint]  # on that line, on the other side, elsewhere


_Walls = TypeAdapter(list[Wall])


def write(file: Path, walls: list[Wall]) -> None:
    notes.keep(file, START, walls)


def read(file: Path) -> dict[str, Wall]:
    return {w.guid: w for w in notes.kept(file, START, _Walls)}


def of(
    wall: Wall, vertices: NDArray[np.floating], faces: NDArray[np.integer]
) -> NDArray[np.integer] | None:
    """For each face, which of the three paints. None: the line is in the middle, and does
    not say which side is which."""
    start, along = np.array(wall.start), np.subtract(wall.end, wall.start)
    across = np.array([-along[1], along[0]]) / np.linalg.norm(along)
    depths = (vertices[:, :2] - start) @ across
    middle = (depths.min() + depths.max()) / 2
    if abs(middle) < MIDDLE:
        return None
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    normals = np.cross(b - a, c - a)
    sizes = np.linalg.norm(normals, axis=1)
    facing = normals[:, :2] @ across / np.where(sizes > 0, sizes, 1) * np.sign(middle)
    return np.where(
        facing < -FACING, REFERENCE, np.where(facing > FACING, OPPOSITE, END)
    )
