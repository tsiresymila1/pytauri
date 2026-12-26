"""The way to Blender, without Blender: a small program answers as it does."""

import json
import sys
from pathlib import Path

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services import realistic

SHOT = {
    "from_": [0, 1, 5],
    "to": [0, 1, 0],
    "fov": 40,
    "width": 64,
    "height": 36,
    "samples": 4,
    "sun": [0, 1, 0],
}
FAKE = """#!{python}
import json, sys
job = json.load(open(sys.argv[-1], encoding="utf-8"))
print("Sample 2/4", flush=True)
print("Mem: 1M | Rendered 1/2 Tiles, Sample 2/4", flush=True)
if job["white"]:
    sys.exit("Traceback: no light")
open(job["out"], "wb").write(open(job["glb"], "rb").read() + b" seen")
"""


def body(**more: object) -> bytes:
    said = json.dumps(SHOT | more).encode()
    return len(said).to_bytes(4, "little") + said + b"glTF..."


@pytest.fixture
def blender(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if sys.platform == "win32":
        pytest.skip("a script is not a program there")
    program = tmp_path / "blender"
    program.write_text(FAKE.format(python=sys.executable))
    program.chmod(0o755)
    monkeypatch.setenv("SCENE_VIEWER_BLENDER", str(program))


@pytest.mark.usefixtures("blender")
def test_a_picture_comes_back_and_says_how_far_it_is() -> None:
    told: list[float] = []
    picture = realistic.Rendering().run(*realistic.parts(body()), told.append)
    assert picture == b"glTF... seen"
    assert told == pytest.approx([0.55, 0.775])


@pytest.mark.usefixtures("blender")
def test_why_it_failed_is_said() -> None:
    with pytest.raises(SceneError, match="no light"):
        realistic.Rendering().run(*realistic.parts(body(white=True)))


@pytest.mark.usefixtures("blender")
def test_it_can_be_stopped() -> None:
    rendering = realistic.Rendering()
    rendering.stop()
    with pytest.raises(SceneError, match="stopped"):
        rendering.run(*realistic.parts(body()))


def test_a_built_app_keeps_the_script_of_blender() -> None:
    assert realistic.SCRIPT.suffix != ".py"  # only compiled there
    compile(realistic.SCRIPT.read_text("utf-8"), "blender_scene", "exec")


def test_what_is_not_a_scene_is_refused() -> None:
    for wrong in (b"", b"\x02\0\0\0{}glTF", b"\xff\xff\xff\xffglTF"):
        with pytest.raises(SceneError):
            realistic.parts(wrong)
