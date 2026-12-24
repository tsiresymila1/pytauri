"""Video export: the page renders each frame, Python encodes them into an MP4."""

from pathlib import Path

from pydantic import BaseModel
from pytauri_wheel import InvokeException

from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services.video import Recorder


class ExportIn(BaseModel):
    path: str
    fps: int = 30


# ponytail: one export at a time (one window); a dict of recorders if that changes
_recorder: Recorder | None = None


@commands.command()
def export_begin(body: ExportIn) -> None:
    global _recorder
    if _recorder is not None:
        _recorder.abort()
    try:
        _recorder = Recorder(Path(body.path), body.fps)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def export_frame(body: bytes) -> None:
    """One JPEG frame, sent raw by the page (no JSON, no base64)."""
    if _recorder is None:
        raise InvokeException("no export in progress")
    _recorder.write(body)


@commands.command()
def export_finish() -> str:
    global _recorder
    if _recorder is None:
        raise InvokeException("no export in progress")
    recorder, _recorder = _recorder, None
    try:
        return str(recorder.close())
    except SceneError as e:
        raise InvokeException(str(e)) from None
