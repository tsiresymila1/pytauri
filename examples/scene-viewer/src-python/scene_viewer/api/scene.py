"""Scenes: open a model file, the sample house or the demo city, as a .glb the page loads."""

from pathlib import Path

from pydantic import BaseModel
from pytauri_wheel import AppHandle, InvokeException, Manager

from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import convert, demo

SAMPLE = Path(__file__).parents[1] / "data/house.ifc"


class OpenIn(BaseModel):
    path: str
    max_faces: int = convert.MAX_FACES


def _cache_dir(app_handle: AppHandle) -> Path:
    # $APPCACHE/scenes: the only directory the page may read (assetProtocol scope)
    return Path(Manager.path(app_handle).app_cache_dir()) / "scenes"


# plain `def`: loading and simplifying a mesh blocks, it runs in a worker thread
@commands.command()
def scene_open(body: OpenIn, app_handle: AppHandle) -> convert.SceneInfo:
    try:
        return convert.to_glb(Path(body.path), _cache_dir(app_handle), body.max_faces)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def scene_sample(app_handle: AppHandle) -> convert.SceneInfo:
    return convert.to_glb(SAMPLE, _cache_dir(app_handle))


@commands.command()
def scene_demo(app_handle: AppHandle) -> convert.SceneInfo:
    return demo.build(_cache_dir(app_handle))
