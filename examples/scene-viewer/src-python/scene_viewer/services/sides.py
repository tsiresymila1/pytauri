"""The colours of the sides of a wall or of a slab. ArchiCAD writes one for the whole of it in
an IFC file, the one of its material, as soon as its sides differ: they are asked to it, and
kept with the file as `notes` are."""

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, TypeAdapter

from scene_viewer.services import notes
from scene_viewer.services.merged import Surface

START = b"/* scene-viewer sides: "
FACING = 0.7  # of a normal: what faces less than this along the thickness is an end
MIDDLE = 0.01  # metres
FIRST, SECOND, END = range(3)


class Paint(BaseModel):
    name: str
    color: tuple[float, float, float]
    alpha: float = 1

    @property
    def surface(self) -> Surface:
        return Surface(self.name, self.color, self.alpha)


class Sided(BaseModel):
    guid: str  # as in the IFC file
    line: tuple[tuple[float, float], tuple[float, float]] | None = None
    """The reference line of a wall. None: a slab."""
    paints: tuple[Paint, Paint, Paint]
    """Of a wall: on that line, on the other side, elsewhere. Of a slab: over, under, around."""


_All = TypeAdapter(list[Sided])


def write(file: Path, sided: list[Sided]) -> None:
    notes.keep(file, START, sided)


def read(file: Path) -> dict[str, Sided]:
    return {s.guid: s for s in notes.kept(file, START, _All)}


def of(
    sided: Sided, vertices: NDArray[np.floating], faces: NDArray[np.integer]
) -> NDArray[np.integer] | None:
    """For each face, which of the three paints. None: the line is in the middle, and does
    not say which side is which."""
    towards = _second(sided, vertices)
    if towards is None:
        return None
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    normals = np.cross(b - a, c - a)
    sizes = np.linalg.norm(normals, axis=1)
    facing = normals @ towards / np.where(sizes > 0, sizes, 1)
    return np.where(facing < -FACING, FIRST, np.where(facing > FACING, SECOND, END))


def _second(sided: Sided, vertices: NDArray[np.floating]) -> NDArray | None:
    """The way that the second side faces."""
    if sided.line is None:
        return np.array([0, 0, -1])
    start, end = np.array(sided.line)
    along = end - start
    across = np.array([-along[1], along[0], 0]) / np.linalg.norm(along)
    depths = (vertices[:, :2] - start) @ across[:2]
    middle = (depths.min() + depths.max()) / 2
    return None if abs(middle) < MIDDLE else across * np.sign(middle)
