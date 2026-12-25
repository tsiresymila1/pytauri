"""Where requests come in: a small HTTP server, for this computer and this user only.

It listens on 127.0.0.1, on any free port, and wants a secret that is new each time the app
starts. Port and secret are in a file that only the user can read.
"""

import hmac
import json
import os
import secrets
import shutil
import socket
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from scene_viewer.agent.place import FILE
from scene_viewer.errors import SceneError

LARGEST = 20_000_000  # bytes of a request
Answer = Callable[[str, dict[str, Any]], Any]


class Door:
    def __init__(self, file: Path, answer: Answer) -> None:
        self.file, self.answer = file, answer
        self.secret = secrets.token_urlsafe(32)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.server.daemon_threads = True

    def open(self) -> None:
        _forget_closed(self.file.parents[1])
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.unlink(missing_ok=True)
        where = {
            "port": self.server.server_port,
            "secret": self.secret,
            "pid": os.getpid(),
        }
        # created for the user only: not made private after it was readable
        handle = os.open(self.file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(where, out)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.file.unlink(missing_ok=True)

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        door = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: Any) -> None:
                pass

            def do_POST(self) -> None:
                given = self.headers.get("Authorization", "")
                if not hmac.compare_digest(
                    given.encode(), f"Bearer {door.secret}".encode()
                ):
                    return self._reply(403, {"error": "wrong secret"})
                size = int(self.headers.get("Content-Length") or 0)
                if size > LARGEST:
                    return self._reply(413, {"error": "too large"})
                try:
                    said = json.loads(self.rfile.read(size))
                    result = door.answer(said["tool"], said.get("arguments") or {})
                    self._reply(200, {"result": result})
                except SceneError as e:
                    self._reply(200, {"error": str(e)})
                except (ValueError, KeyError, TypeError) as e:
                    self._reply(400, {"error": f"bad request: {e}"})

            def _reply(self, status: int, content: dict[str, Any]) -> None:
                body = json.dumps(content).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        return Handler


def is_open(file: Path) -> bool:
    """Does an app still listen there? A closed one may have left its file."""
    try:
        port = json.loads(file.read_text("utf-8"))["port"]
        socket.create_connection(("127.0.0.1", port), 2).close()
    except TimeoutError:
        return True  # it is only busy
    except (OSError, ValueError, KeyError):
        return False
    return True


def _forget_closed(doors: Path) -> None:
    for file in doors.glob(f"*/{FILE}"):
        if not is_open(file):
            shutil.rmtree(file.parent, ignore_errors=True)


class Waiting:
    """Requests that were sent to the page, until it answers."""

    def __init__(self) -> None:
        self._events: dict[str, threading.Event] = {}
        self._answers: dict[str, dict[str, Any]] = {}

    def ask(self, send: Callable[[str], None], seconds: float) -> Any:
        """`send`: gets the name of the request, that `answer` must give back."""
        name = secrets.token_hex(8)
        event = self._events[name] = threading.Event()
        try:
            send(name)
            if not event.wait(seconds):
                raise SceneError("the app does not answer: is its window open?")
            answer = self._answers.pop(name)
        finally:
            del self._events[name]
        if answer.get("error"):
            raise SceneError(answer["error"])
        return answer.get("result")

    def answer(self, name: str, answer: dict[str, Any]) -> None:
        if event := self._events.get(name):
            self._answers[name] = answer
            event.set()
