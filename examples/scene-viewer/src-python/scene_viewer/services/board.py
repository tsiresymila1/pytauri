"""The presentation board: an A3 PDF of drawings at a true scale, and the quantities."""

import io
from datetime import date
from pathlib import Path

from fpdf import FPDF
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from scene_viewer.errors import SceneError
from scene_viewer.services import quantities
from scene_viewer.services.building import Building

SHEET = (420, 297)  # millimetres: A3, lying
MARGIN = 12
FOOT = 18  # height of the title at the bottom of each sheet
INK, QUIET, LINE = (27, 35, 41), (93, 104, 113), (200, 206, 211)
ROWS = 30  # of a table, on a sheet


class Drawing(BaseModel):
    """What the page says of a picture it sends."""

    title: str
    width: float = Field(gt=0, le=400)  # millimetres on the paper
    height: float = Field(gt=0, le=290)
    scale: int | None = None  # 100 for 1:100; None: a view, not a drawing
    north: float | None = None  # degrees, for a plan


class Board:
    def __init__(self) -> None:
        self.sheets: list[tuple[Drawing, Image.Image]] = []

    def add(self, drawing: Drawing, picture: bytes) -> None:
        try:
            image = Image.open(io.BytesIO(picture))
            image.load()
        except (UnidentifiedImageError, OSError):
            raise SceneError("the page did not send a picture") from None
        self.sheets.append((drawing, image))

    def save(self, path: Path, building: Building | None, name: str) -> Path:
        if not self.sheets:
            raise SceneError("there is no drawing to put on the board")
        paper = _Paper(name)
        for drawing, picture in self.sheets:
            paper.sheet(drawing.title, drawing.scale)
            _picture(paper, drawing, picture)
        if building:
            _tables(paper, building)
        path = path.with_suffix(".pdf")
        try:
            paper.output(str(path))
        except OSError as e:
            raise SceneError(f"cannot write the board: {e.strerror}") from None
        return path


class _Paper(FPDF):
    def __init__(self, name: str) -> None:
        super().__init__(orientation="L", format="A3")
        self.set_auto_page_break(False)
        self.set_title(name)
        self.set_creator("Scene Viewer")
        self.name = name

    def sheet(self, title: str, scale: int | None = None) -> None:
        self.add_page()
        wide, high = SHEET
        top = high - MARGIN - FOOT + 4
        self.set_draw_color(*LINE)
        self.line(MARGIN, top, wide - MARGIN, top)
        self.write_at(MARGIN, top + 3, self.name, 13, bold=True)
        self.write_at(MARGIN, top + 9.5, title, 10, color=QUIET)
        today = f"{date.today():%d.%m.%Y}   {self.page_no()}"
        self.write_at(wide - MARGIN - 60, top + 3, today, 9, QUIET, right=60)
        if scale:
            self.write_at(wide - MARGIN - 60, top + 9, f"1:{scale}", 11, right=60)
            self._ruler(wide - MARGIN - 120, top + 10, scale)

    def write_at(
        self,
        x: float,
        y: float,
        text: str,
        size: float,
        color: tuple[int, int, int] = INK,
        bold: bool = False,
        right: float = 0,
    ) -> None:
        """`right`: the width in which it is pushed to the right."""
        if not text:
            return
        self.set_font("Helvetica", "B" if bold else "", size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        # ponytail: the fonts of every PDF reader only know Latin letters; add a font file
        # for the others
        known = text.encode("latin-1", "replace").decode("latin-1")
        self.cell(right or None, 5, known, align="R" if right else "L")

    def _ruler(self, x: float, y: float, scale: int) -> None:
        """What one measures with, when the sheet was not printed at its size."""
        metre = 1000 / scale
        step = next((s for s in (1, 2, 5, 10, 20) if s * metre >= 8), 50)
        self.set_draw_color(*INK)
        for i in range(4):
            left = x + i * step * metre
            self.set_fill_color(*(INK if i % 2 == 0 else (255, 255, 255)))
            self.rect(left, y, step * metre, 1.4, style="DF")
        self.write_at(x - 1, y - 5, "0", 7, QUIET)
        self.write_at(x + 4 * step * metre - 4, y - 5, f"{4 * step} m", 7, QUIET)


def _picture(paper: _Paper, drawing: Drawing, picture: Image.Image) -> None:
    room = (SHEET[0] - 2 * MARGIN, SHEET[1] - 2 * MARGIN - FOOT)
    x = MARGIN + (room[0] - drawing.width) / 2
    y = MARGIN + (room[1] - drawing.height) / 2
    paper.image(picture, x, y, drawing.width, drawing.height)
    if drawing.north is not None:
        with paper.rotation(-drawing.north, SHEET[0] - 28, 30):
            paper.set_fill_color(*INK)
            top, x = 19, SHEET[0] - 28
            paper.polygon([(x, top), (x - 4, top + 14), (x, top + 11)], style="F")
            paper.set_draw_color(*INK)
            paper.polygon([(x, top), (x + 4, top + 14), (x, top + 11)], style="D")
        paper.write_at(SHEET[0] - 30, 38, "N", 11, bold=True)


def _tables(paper: _Paper, building: Building) -> None:
    rows = [
        (r.kind, r.material, str(r.count), f"{r.area:.1f}", f"{r.volume or 0:.2f}")
        for r in quantities.schedule(building.elements)
    ]
    head = ("Element", "Material", "Count", "Area m²", "Volume m³")
    _table(paper, "Quantities", head, rows, (80, 150, 30, 45, 45))
    rooms = [
        (r.name, r.storey, f"{r.area:.1f}", f"{r.height:.2f}") for r in building.rooms
    ]
    if rooms:
        rooms.append(
            (
                "Total",
                "",
                f"{sum(r.area for r in building.rooms if not r.outside):.1f}",
                "",
            )
        )
        _table(
            paper,
            "Rooms",
            ("Room", "Storey", "Area m²", "Height m"),
            rooms,
            (110, 110, 45, 45),
        )


def _table(
    paper: _Paper,
    title: str,
    head: tuple[str, ...],
    rows: list[tuple[str, ...]],
    widths: tuple[int, ...],
) -> None:
    for start in range(0, len(rows), ROWS):
        paper.sheet(title)
        paper.write_at(MARGIN, MARGIN, title, 18, bold=True)
        for i, row in enumerate([head, *rows[start : start + ROWS]]):
            y = MARGIN + 14 + i * 7.4
            x = float(MARGIN)
            for k, (text, wide) in enumerate(zip(row, widths, strict=True)):
                figures = k >= len(row) - (3 if len(row) == 5 else 2)
                color = QUIET if i == 0 else INK
                paper.write_at(x, y, text, 10, color, right=wide if figures else 0)
                x += wide
            paper.set_draw_color(*LINE)
            paper.line(MARGIN, y + 6, MARGIN + sum(widths), y + 6)
