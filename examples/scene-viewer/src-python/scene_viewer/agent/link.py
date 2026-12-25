"""The side of the agent: finds the app, opens it when needed, and asks it things."""

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from scene_viewer.agent.place import FILE, data_dir

START = 90  # seconds for the app to open, the first time it is slow
PATIENCE = 1800  # seconds: a long film


class AppError(Exception):
    """What the app answers when it cannot do something: the agent reads it and corrects."""


class Link:
    def __init__(self, file: Path | None = None) -> None:
        self.file = file or data_dir() / FILE

    def ask(self, tool: str, **arguments: Any) -> Any:
        given = {k: v for k, v in arguments.items() if v is not None}
        if not self._alive():
            self._open()
        return self._send(tool, given, PATIENCE)

    def _alive(self, starting: bool = False) -> bool:
        try:
            self._send("source", {}, 8)
        except AppError:
            return True  # it answers, even to complain
        except TimeoutError:
            return not starting  # it is busy, with a large building: not another app
        except (OSError, ValueError, KeyError):
            return False
        return True

    def _open(self) -> None:
        self.file.unlink(missing_ok=True)
        subprocess.Popen(
            [sys.executable, "-m", "scene_viewer"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,  # stdout is for the agent
            stderr=subprocess.DEVNULL,
            start_new_session=True,  # it stays open when the agent leaves
        )
        end = time.monotonic() + START
        while time.monotonic() < end:
            time.sleep(0.5)
            if self.file.exists() and self._alive(starting=True):
                return
        raise AppError("the app did not open")

    def _send(self, tool: str, arguments: dict[str, Any], seconds: float) -> Any:
        where = json.loads(self.file.read_text("utf-8"))
        request = urllib.request.Request(
            f"http://127.0.0.1:{where['port']}",
            json.dumps({"tool": tool, "arguments": arguments}).encode(),
            {"Authorization": f"Bearer {where['secret']}"},
        )
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with direct.open(request, timeout=seconds) as answer:
                said = json.load(answer)
        except urllib.error.HTTPError as e:
            said = json.load(e)
        if "error" in said:
            raise AppError(said["error"])
        return said["result"]
