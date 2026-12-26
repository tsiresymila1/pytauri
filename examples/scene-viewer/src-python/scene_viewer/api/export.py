"""Photos and videos: the page renders each picture, Python writes it, or makes an MP4."""

import hashlib
import os
import shutil
import time
from pathlib import Path
from urllib.parse import unquote

from pydantic import BaseModel
from pytauri.ipc import Headers
from pytauri_wheel import AppHandle, InvokeException, Manager

from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import photo
from scene_viewer.services.video import Recorder

DAY = 86_400  # seconds


class ExportIn(BaseModel):
    fps: int = 30


class KeepIn(BaseModel):
    path: str  # where to put the film
    film: str | None = None  # one that was kept already; the last one otherwise


class FilmIn(BaseModel):
    path: str


def _films(app_handle: AppHandle) -> Path:
    """Of this app: another one that is open makes its own."""
    return Path(Manager.path(app_handle).app_cache_dir()) / "films" / str(os.getpid())


def _new_take(app_handle: AppHandle) -> Path:
    folder = _films(app_handle)
    folder.mkdir(parents=True, exist_ok=True)
    for left in folder.parent.iterdir():  # by apps that were closed
        if left != folder and time.time() - left.stat().st_mtime > DAY:
            shutil.rmtree(left) if left.is_dir() else left.unlink(missing_ok=True)
    for old in folder.glob("*.mp4"):  # only the last one can still be kept
        old.unlink(missing_ok=True)
    return folder / f"{time.time_ns()}.mp4"  # a new name: the page keeps films by name


# ponytail: one export at a time (one window); a dict of recorders if that changes
_recorder: Recorder | None = None


@commands.command()
def export_begin(body: ExportIn, app_handle: AppHandle) -> None:
    """A film is first made in the cache: it is kept, or not, once it was seen."""
    global _recorder
    if _recorder is not None:
        _recorder.abort()
    try:
        _recorder = Recorder(_new_take(app_handle), body.fps)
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


@commands.command()
def film_keep(body: KeepIn, app_handle: AppHandle) -> str:
    if body.film:
        take = _film(body.film)
    else:
        take = max(_films(app_handle).glob("*.mp4"), default=None)
    if take is None:
        raise InvokeException("there is no film to keep")
    try:
        return shutil.copyfile(take, Path(body.path).with_suffix(".mp4")).as_posix()
    except OSError as e:
        raise InvokeException(f"cannot save the film: {e.strerror}") from None


@commands.command()
def film_show(body: FilmIn, app_handle: AppHandle) -> str:
    """The page only reads its cache: a film that was kept elsewhere is linked there."""
    film = _film(body.path)
    if film is None:
        raise InvokeException("this film was moved")
    key = f"{film.resolve()}|{film.stat().st_mtime_ns}"
    folder = _films(app_handle).with_name("shown")
    linked = folder / f"{hashlib.sha1(key.encode()).hexdigest()[:16]}.mp4"
    if not linked.exists():
        folder.mkdir(parents=True, exist_ok=True)
        try:
            linked.hardlink_to(film.resolve())
        except OSError:  # on another disk
            shutil.copyfile(film, linked)
    return str(linked)


def _film(path: str) -> Path | None:
    film = Path(path)
    return film if film.suffix.lower() == ".mp4" and film.is_file() else None


@commands.command()
def photo_save(body: bytes, headers: Headers) -> str:
    """The picture is the body, raw; `x-path`, percent-encoded, says where to write it."""
    path = unquote(dict(headers).get(b"x-path", b"").decode())
    try:
        return str(photo.save(Path(path), body))
    except SceneError as e:
        raise InvokeException(str(e)) from None
