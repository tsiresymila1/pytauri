"""A wall with another colour inside: ArchiCAD tells it, its IFC file does not."""

from pathlib import Path

import numpy as np
import pytest
import trimesh
from scene_viewer.services import notes, sides

DARK, PALE, END = (
    sides.Paint(name=n, color=(v, v, v))
    for n, v in zip("abc", (0.2, 0.8, 0.5), strict=True)
)


def wall(start: tuple, end: tuple) -> sides.Sided:
    return sides.Sided(guid="w", line=(start, end), paints=(DARK, PALE, END))


@pytest.mark.parametrize(
    ("y", "outside"),
    [(0.0, -1), (0.2, 1)],  # the line is on the south side, or on the north side
)
def test_each_side_has_its_paint(y: float, outside: int) -> None:
    box = trimesh.creation.box(bounds=[(0, 0, 0), (4, 0.2, 3)])
    faces = np.array(box.faces)
    for ends in (((0, y), (4, y)), ((4, y), (0, y))):  # drawn one way or the other
        found = sides.of(wall(*ends), np.array(box.vertices), faces)
        assert found is not None
        across = box.face_normals[:, 1].round()
        assert (found[across == outside] == sides.FIRST).all()
        assert (found[across == -outside] == sides.SECOND).all()
        assert (found[across == 0] == sides.END).all()


def test_a_slab_has_tiles_over_it_and_a_ceiling_under_it() -> None:
    box = trimesh.creation.box(bounds=[(0, 0, 0), (4, 4, 0.2)])
    slab = sides.Sided(guid="s", paints=(DARK, PALE, END))
    found = sides.of(slab, np.array(box.vertices), np.array(box.faces))
    assert found is not None
    up = box.face_normals[:, 2].round()
    assert (found[up == 1] == sides.FIRST).all()
    assert (found[up == -1] == sides.SECOND).all()
    assert (found[up == 0] == sides.END).all()


def test_a_line_in_the_middle_says_nothing() -> None:
    box = trimesh.creation.box(bounds=[(0, 0, 0), (4, 0.2, 3)])
    line = wall((0, 0.1), (4, 0.1))
    assert sides.of(line, np.array(box.vertices), np.array(box.faces)) is None


def test_they_are_kept_beside_the_notes(tmp_path: Path) -> None:
    file = tmp_path / "a.ifc"
    file.write_text("ISO-10303-21;")
    written = notes.Note(text="HALL */", floor=0, x=1, y=2)
    notes.write(file, [written])
    sides.write(file, [wall((0, 0), (4, 0))])
    assert notes.read(file) == [written]
    assert sides.read(file) == {"w": wall((0, 0), (4, 0))}
