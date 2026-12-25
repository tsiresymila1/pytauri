"""The conversion in another process.

The IFC library keeps Python's lock while it works, and the window needs that lock for each
of its events: in this process, a thread is not enough for the window to stay alive.
"""

import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel

from scene_viewer.errors import SceneError
from scene_viewer.services import convert


class Answer(BaseModel):
    scene: convert.SceneInfo | None = None
    error: str | None = None


def to_glb(
    src: Path, out_dir: Path, max_faces: int = convert.MAX_FACES
) -> convert.SceneInfo:
    """The same as `convert.to_glb`."""
    done = subprocess.run(
        [sys.executable, "-m", __name__, str(src), str(out_dir), str(max_faces)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
        # Windows: no console appears
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    lines = done.stdout.splitlines()  # a library may have written before the answer
    if done.returncode or not lines:
        sys.stderr.write(done.stderr.decode("utf-8", "replace"))
        raise SceneError(
            f"cannot read {src.name}: the conversion stopped ({done.returncode})"
        )
    answer = Answer.model_validate_json(lines[-1])
    if answer.scene is None:
        raise SceneError(answer.error or f"cannot read {src.name}")
    return answer.scene


def _main(src: str, out_dir: str, max_faces: str) -> None:
    try:
        scene = convert.to_glb(Path(src), Path(out_dir), int(max_faces))
        answer = Answer(scene=scene)
    except SceneError as e:
        answer = Answer(error=str(e))
    # bytes: the console of Windows is not in UTF-8
    sys.stdout.buffer.write(b"\n" + answer.model_dump_json().encode() + b"\n")


if __name__ == "__main__":
    _main(*sys.argv[1:])
