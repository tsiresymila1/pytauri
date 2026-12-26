"""Realistic pictures, by the Blender of this computer, in the background."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from scene_viewer.errors import SceneError

SCRIPT = Path(__file__).with_name("blender_scene.txt")
"""Python, for the one of Blender. Not named .py: an app that is built only keeps its modules
compiled, for another version of Python than the one of Blender."""
MISSING = (
    "Blender is not on this computer. It is free: https://www.blender.org/download. "
    "Version 4.2 or later"
)
SAMPLE = re.compile(rb"(?:Rendered (\d+)/(\d+) Tiles.*?)?Sample (\d+)/(\d+)")
"""A large picture is made in tiles, one after the other."""
NO_ARCHIVE = {"CYCLES_METAL_DISABLE_BINARY_ARCHIVES": "1"}
"""On a Mac, two Blenders at once may wait for each other for ever, on the file where macOS
keeps what was compiled for the graphics card."""
FIRST = 0.1  # of the time: reading the scene, and measuring its light


class Lamp(BaseModel):
    position: tuple[float, float, float]
    power: float
    color: tuple[float, float, float]
    spot: bool


class Shot(BaseModel):
    """With y up, as in the page."""

    from_: tuple[float, float, float]
    to: tuple[float, float, float]
    fov: float  # degrees, from the bottom to the top
    width: int
    height: int
    samples: int = 128
    sun: tuple[float, float, float]  # towards it
    clouds: float = 0
    weather: str = "clear"
    exposure: float = 0  # stops
    white: bool = False
    lamps: list[Lamp] = []


def find() -> str | None:
    if told := os.environ.get("SCENE_VIEWER_BLENDER"):
        return told
    places: list[Path] = []
    if sys.platform == "darwin":
        for folder in (Path("/Applications"), Path.home() / "Applications"):
            places += folder.glob("Blender*.app/Contents/MacOS/Blender")
    elif sys.platform == "win32":
        programs = Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
        places += programs.glob("Blender Foundation/Blender */blender.exe")
    # the last version: "Blender 5.0" comes after "Blender 4.2"
    return str(max(places)) if places else shutil.which("blender")


def parts(body: bytes) -> tuple[Shot, bytes]:
    """The page sends both at once: four bytes that say how long the first one is, the shot
    in JSON, then the scene as a .glb."""
    size = int.from_bytes(body[:4], "little")
    shot, scene = body[4 : 4 + size], body[4 + size :]
    if not scene.startswith(b"glTF"):
        raise SceneError("the page did not send a scene")
    try:
        return Shot.model_validate_json(shot), scene
    except ValueError:
        raise SceneError("the page did not say how to take the picture") from None


class Rendering:
    """One picture. `stop` may be called from another thread."""

    def __init__(self) -> None:
        self._process: subprocess.Popen[bytes] | None = None
        self.stopped = False

    def run(
        self, shot: Shot, scene: bytes, tell: Callable[[float], None] = lambda _: None
    ) -> bytes:
        """The picture, as a JPEG. `tell` gets how much is done, from 0 to 1."""
        program = find()
        if program is None:
            raise SceneError(MISSING)
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "scene.glb").write_bytes(scene)
            job = shot.model_dump() | {
                "from": shot.from_,
                "glb": str(folder / "scene.glb"),
                "out": str(folder / "picture.jpg"),
            }
            (folder / "job.json").write_text(json.dumps(job), "utf-8")
            said = self._blender(program, folder / "job.json", shot.samples, tell)
            picture = folder / "picture.jpg"
            if self.stopped:
                raise SceneError("stopped")
            if not picture.exists():
                why = said[said.rfind("Traceback") :] if "Traceback" in said else said
                sys.stderr.write(why)
                raise SceneError(f"Blender could not make the picture: {why[-300:]}")
            return picture.read_bytes()

    def stop(self) -> None:
        self.stopped = True
        if self._process:
            self._process.kill()

    def _blender(
        self, program: str, job: Path, samples: int, tell: Callable[[float], None]
    ) -> str:
        command = [program, "-b", "--factory-startup", "--python-exit-code", "1"]
        command += ["--python", str(SCRIPT), "--", str(job)]
        self._process = subprocess.Popen(
            command,
            env={**os.environ, **NO_ARCHIVE},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if self.stopped:
            self._process.kill()
        last: list[bytes] = []
        assert self._process.stdout
        for line in self._process.stdout:
            last = [*last[-200:], line]
            seen = SAMPLE.search(line)
            # the small picture that measures the light has fewer samples
            if seen and int(seen[4]) == samples:
                tiles, all_tiles = int(seen[1] or 0), int(seen[2] or 1)
                part = min(1, (tiles + int(seen[3]) / samples) / all_tiles)
                tell(FIRST + (1 - FIRST) * part)
        self._process.wait()
        return b"".join(last).decode("utf-8", "replace").strip()
