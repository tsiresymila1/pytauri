"""Realistic pictures: the page sends its scene, Blender makes the picture."""

import base64

from pytauri_wheel import InvokeException

from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import realistic

# ponytail: one at a time, they take the whole graphics card
_now: realistic.Rendering | None = None
_done = 0.0


@commands.command()
def realistic_picture(body: bytes) -> str:
    """The scene is the body, raw: see `realistic.parts`. Returns a data: URL, a JPEG."""
    global _now, _done
    if _now is not None:
        raise InvokeException("Blender is already making a picture")
    _now, _done = realistic.Rendering(), 0.0

    def tell(done: float) -> None:
        global _done
        _done = max(_done, done)  # between two tiles, Blender counts one twice

    try:
        picture = _now.run(*realistic.parts(body), tell)
    except SceneError as e:
        raise InvokeException(str(e)) from None
    finally:
        _now = None
    return f"data:image/jpeg;base64,{base64.b64encode(picture).decode()}"


@commands.command()
def realistic_done() -> float:
    """How much of the picture is made, from 0 to 1."""
    return _done


@commands.command()
def realistic_stop() -> None:
    if _now is not None:
        _now.stop()
