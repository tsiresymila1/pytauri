"""The project that is open in ArchiCAD, without exporting it by hand.

ArchiCAD answers to JSON commands on this computer. The free Tapir add-on teaches it more of
them, among which saving the project as IFC. Nothing is changed in the project.
"""

import contextlib
import json
import math
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from scene_viewer.errors import SceneError
from scene_viewer.services import notes

PORTS = range(19723, 19744)  # one for each ArchiCAD that runs
QUICK = 0.4  # seconds, to know whether somebody is there
SLOW = 900  # seconds: a large building takes minutes to export
LONGEST = 40  # letters
SCALE = 100  # of the plans: texts have the size they have on paper
NOBODY = "ArchiCAD is not running: open your project in it, then try again"
NO_TAPIR = (
    "ArchiCAD needs the free Tapir add-on to share its project: "
    "https://github.com/ENZYME-APD/tapir-archicad-automation"
)


def fetch(folder: Path) -> Path:
    """Save the open project as IFC in `folder`. Always the same file for a project: what
    was added to the building in this app is still there the next time."""
    port = _find()
    info = _tapir(port, "GetProjectInfo", {})
    name = info.get("projectName") or Path(info.get("projectPath") or "Project").stem
    folder.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w .-]+", "_", name).strip() or "Project"
    file = folder / f"{safe}.ifc"
    before = file.stat().st_mtime_ns if file.exists() else None
    _tapir(port, "IFCFileOperation", {"method": "save", "ifcFilePath": str(file)}, SLOW)
    if not file.exists() or file.stat().st_mtime_ns == before:
        raise SceneError(
            "ArchiCAD did not save the project: is a window waiting there?"
        )
    # what is written on the plans is not in the file: it names the rooms
    with contextlib.suppress(SceneError, LookupError, TypeError):
        notes.write(file, _texts(port))
    return file


def _texts(port: int) -> list[notes.Note]:
    """Where each text is, in the middle of it."""
    listed = _tapir(port, "GetElementsByType", {"elementType": "Text"})["elements"]
    if not listed:
        return []
    levels = {s["index"]: s["level"] for s in _tapir(port, "GetStories", {})["stories"]}
    told = _tapir(port, "GetDetailsOfElements", {"elements": listed})
    found = []
    for item in told["detailsOfElements"]:
        details = item.get("details") or {}
        text = " ".join(str(details.get("text", "")).split())
        if not text or len(text) > LONGEST or item.get("floorIndex") not in levels:
            continue  # a title block is not the name of a room
        place, angle = details["position"], details.get("angle", 0)
        high = details.get("height", 3) / 1000 * SCALE
        along, down = len(text) * high * 0.35, high / 2
        if not str((details.get("style") or {}).get("anchor", "")).startswith("Left"):
            along = 0
        x = place["x"] + math.cos(angle) * along + math.sin(angle) * down
        y = place["y"] + math.sin(angle) * along - math.cos(angle) * down
        floor = levels[item["floorIndex"]]
        found.append(notes.Note(text=text, floor=floor, x=x, y=y))
    return found


def _find() -> int:
    for port in PORTS:
        try:
            if _send(port, {"command": "API.IsAlive"}, QUICK).get("succeeded"):
                return port
        except (OSError, ValueError):
            continue
    raise SceneError(NOBODY)


def _tapir(
    port: int, name: str, parameters: dict[str, Any], timeout: float = 20
) -> dict[str, Any]:
    command = {
        "command": "API.ExecuteAddOnCommand",
        "parameters": {
            "addOnCommandId": {"commandNamespace": "TapirCommand", "commandName": name},
            "addOnCommandParameters": parameters,
        },
    }
    try:
        answer = _send(port, command, timeout)
    except TimeoutError:
        raise SceneError(
            "ArchiCAD does not answer: is a window waiting there?"
        ) from None
    except (OSError, ValueError) as e:
        raise SceneError(f"ArchiCAD stopped answering: {e}") from None
    if not answer.get("succeeded"):
        # 4010: this add-on command is not known
        error = answer.get("error", {})
        unknown = error.get("code") == 4010 or "not found" in str(error).lower()
        said = error.get("message", "unknown reason")
        raise SceneError(NO_TAPIR if unknown else f"ArchiCAD refused: {said}")
    result = answer.get("result", {}).get("addOnCommandResponse", {})
    if result.get("success") is False or "error" in result:
        raise SceneError(
            f"ArchiCAD refused: {result.get('error', {}).get('message', name)}"
        )
    return result


def _send(port: int, command: dict[str, Any], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}",
        json.dumps(command).encode(),
        {"Content-Type": "application/json"},
    )
    # never through a proxy: it is this computer
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with direct.open(request, timeout=timeout) as answer:
        return json.load(answer)
