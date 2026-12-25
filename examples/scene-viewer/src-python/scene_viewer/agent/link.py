"""The side of the agent: finds the app, opens it when needed, and asks it things."""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from scene_viewer.agent.door import is_open
from scene_viewer.agent.place import DOORS, FILE, VARIABLE, data_dir

START = 90  # seconds for the app to open, the first time it is slow
PATIENCE = 7200  # seconds: a long film


class AppError(Exception):
    """What the app answers when it cannot do something: the agent reads it and corrects."""


class Link:
    """To the app of the chat, when it says which one it is: never to another. Otherwise to
    the last one that was opened, and to the same one as long as it is there."""

    def __init__(self, file: Path | None = None) -> None:
        told = os.environ.get(VARIABLE)
        self.own = file or (Path(told) if told else None)
        self.file = self.own

    def ask(self, tool: str, **arguments: Any) -> Any:
        given = {k: v for k, v in arguments.items() if v is not None}
        if self.own:
            if not is_open(self.own):
                raise AppError("the window of this chat was closed")
        elif not self.file or not is_open(self.file):
            self.file = self._last() or self._open()
        return self._send(tool, given, PATIENCE)

    def _last(self) -> Path | None:
        files = (data_dir() / DOORS).glob(f"*/{FILE}")
        opened = sorted(
            (f for f in files if is_open(f)), key=lambda f: f.stat().st_mtime
        )
        return opened[-1] if opened else None

    def _open(self) -> Path:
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
            self.file = self._last()
            if self.file and self._answers():
                return self.file
        raise AppError("the app did not open")

    def _answers(self) -> bool:
        """The page is there: before that, it does not hear what is asked."""
        try:
            self._send("source", {}, 8)
        except AppError:
            return True  # even to complain
        except (OSError, ValueError, KeyError):
            return False
        return True

    def _send(self, tool: str, arguments: dict[str, Any], seconds: float) -> Any:
        assert self.file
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
