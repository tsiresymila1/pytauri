"""The presentation board: the page draws, Python makes the PDF."""

from pathlib import Path
from urllib.parse import unquote

from pydantic import BaseModel, ValidationError
from pytauri.ipc import Headers
from pytauri_wheel import InvokeException

from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services.board import Board, Drawing
from scene_viewer.services.building import Building


class BoardIn(BaseModel):
    path: str
    name: str
    building: Building | None


_board = Board()


@commands.command()
def board_begin() -> None:
    global _board
    _board = Board()


@commands.command()
def board_add(body: bytes, headers: Headers) -> None:
    """The picture is the body, raw; `x-drawing`, percent-encoded JSON, says what it is."""
    said = unquote(dict(headers).get(b"x-drawing", b"").decode())
    try:
        _board.add(Drawing.model_validate_json(said), body)
    except (SceneError, ValidationError) as e:
        raise InvokeException(str(e)) from None


@commands.command()
def board_save(body: BoardIn) -> str:
    try:
        return str(_board.save(Path(body.path), body.building, body.name))
    except SceneError as e:
        raise InvokeException(str(e)) from None
