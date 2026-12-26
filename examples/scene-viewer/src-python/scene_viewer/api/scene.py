"""Scenes: open a model file, the sample house or the demo city, as a .glb the page loads."""

import contextlib
from pathlib import Path

from pydantic import BaseModel
from pytauri_wheel import AppHandle, InvokeException, Manager

from scene_viewer.agent.place import elsewhere
from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import apart, archicad, convert, demo, project

SAMPLE = Path(__file__).parents[1] / "data/house.ifc"


class OpenIn(BaseModel):
    path: str
    max_faces: int = convert.MAX_FACES


def data_dir(app_handle: AppHandle) -> Path:
    return elsewhere() or Path(Manager.path(app_handle).app_data_dir())


def _cache_dir(app_handle: AppHandle) -> Path:
    # $APPCACHE/scenes: the only directory the page may read (assetProtocol scope)
    return Path(Manager.path(app_handle).app_cache_dir()) / "scenes"


# plain `def`: these wait, in a worker thread. The conversion itself is in another process
@commands.command()
def scene_open(body: OpenIn, app_handle: AppHandle) -> convert.SceneInfo:
    path = Path(body.path)
    try:
        if path.suffix.lower() == project.SUFFIX:
            path, changes = project.open_file(path, data_dir(app_handle) / "opened")
            project.save(data_dir(app_handle) / "projects", str(path), changes)
        return apart.to_glb(path, _cache_dir(app_handle), body.max_faces)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def scene_sample(app_handle: AppHandle) -> convert.SceneInfo:
    return convert.to_glb(SAMPLE, _cache_dir(app_handle))


@commands.command()
def scene_last(app_handle: AppHandle) -> convert.SceneInfo:
    """What was open the last time; the first time, the sample house."""
    path = project.last(data_dir(app_handle))
    if path is not None and path != SAMPLE:
        with contextlib.suppress(SceneError):
            return apart.to_glb(path, _cache_dir(app_handle))
    return convert.to_glb(SAMPLE, _cache_dir(app_handle))


@commands.command()
def scene_demo(app_handle: AppHandle) -> convert.SceneInfo:
    return demo.build(_cache_dir(app_handle))


@commands.command()
def scene_from_archicad(app_handle: AppHandle) -> convert.SceneInfo:
    try:
        file = archicad.fetch(data_dir(app_handle) / "archicad")
        return apart.to_glb(file, _cache_dir(app_handle))
    except SceneError as e:
        raise InvokeException(str(e)) from None
