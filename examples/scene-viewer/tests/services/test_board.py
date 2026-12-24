"""The board is a PDF of A3 sheets."""

import io
from pathlib import Path

import pytest
from PIL import Image
from scene_viewer.errors import SceneError
from scene_viewer.services import convert
from scene_viewer.services.board import Board, Drawing

HOUSE = Path(__file__).parents[2] / "src-python/scene_viewer/data/house.ifc"


def _picture() -> bytes:
    file = io.BytesIO()
    Image.new("RGB", (400, 200), "white").save(file, "JPEG")
    return file.getvalue()


def test_a_board_has_a_sheet_for_each_drawing_and_the_tables(tmp_path: Path) -> None:
    building = convert.to_glb(HOUSE, tmp_path).building
    board = Board()
    board.add(Drawing(title="View", width=390, height=195), _picture())
    plan = Drawing(title="Étage 1 — ﷽", width=200, height=100, scale=100, north=30)
    board.add(plan, _picture())
    pdf = board.save(tmp_path / "board", building, "Larch House").read_bytes()
    assert pdf.startswith(b"%PDF")
    assert pdf.count(b"/Type /Page\n") == 4  # view, plan, quantities, rooms


def test_what_is_not_a_picture_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SceneError, match="did not send"):
        Board().add(Drawing(title="", width=1, height=1), b"no")
    with pytest.raises(SceneError, match="no drawing"):
        Board().save(tmp_path / "a.pdf", None, "")
