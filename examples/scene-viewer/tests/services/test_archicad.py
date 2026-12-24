"""The link with ArchiCAD, with a small server that answers as it does."""

import json
import shutil
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services import archicad

WALLS = Path(__file__).parent / "walls.ifc"


class FakeArchicad(BaseHTTPRequestHandler):
    tapir = True

    def log_message(self, *_: Any) -> None:
        pass

    def do_POST(self) -> None:
        said = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        answer = json.dumps(self.answer(said)).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(answer)

    def answer(self, said: dict[str, Any]) -> dict[str, Any]:
        if said["command"] == "API.IsAlive":
            return {"succeeded": True, "result": {"isAlive": True}}
        if not self.tapir:
            return {"succeeded": False, "error": {"code": 4010, "message": "?"}}
        wanted = said["parameters"]
        assert wanted["addOnCommandId"]["commandNamespace"] == "TapirCommand"
        given = wanted["addOnCommandParameters"]
        result: dict[str, Any] = {"projectName": "Été / tour"}
        if wanted["addOnCommandId"]["commandName"] == "IFCFileOperation":
            assert given["method"] == "save"
            shutil.copyfile(WALLS, given["ifcFilePath"])
            result = {"success": True}
        return {"succeeded": True, "result": {"addOnCommandResponse": result}}


@pytest.fixture
def running(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    server = HTTPServer(("127.0.0.1", 0), FakeArchicad)
    monkeypatch.setattr(archicad, "PORTS", [server.server_port])
    monkeypatch.setattr(FakeArchicad, "tapir", True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield
    server.shutdown()


@pytest.mark.usefixtures("running")
def test_the_open_project_is_saved_always_in_the_same_file(tmp_path: Path) -> None:
    file = archicad.fetch(tmp_path)
    assert file.name == "Été _ tour.ifc"
    assert file.read_bytes() == WALLS.read_bytes()
    assert archicad.fetch(tmp_path) == file


@pytest.mark.usefixtures("running")
def test_without_tapir_it_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeArchicad, "tapir", False)
    with pytest.raises(SceneError, match="Tapir"):
        archicad.fetch(tmp_path)


def test_without_archicad_it_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(archicad, "PORTS", [1])
    with pytest.raises(SceneError, match="not running"):
        archicad.fetch(tmp_path)
