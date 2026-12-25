"""What `pytauri-next dev` and `android dev` share: the keys, the port of the dev server."""

from __future__ import annotations

import contextlib
import queue
import re
import socket
import sys
import threading
from collections.abc import Iterator

HELP = "r: restart the app   q: quit   h: help"


class Keys:
    """The keys pressed in the terminal, or the lines sent to a standard input that is a pipe.

    `r` + Enter works everywhere; a terminal does not need Enter.
    """

    def __init__(self) -> None:
        self._keys: queue.SimpleQueue[str] = queue.SimpleQueue()
        self.active = False

    def pop(self) -> str | None:
        """The next key, in lower case, or `None`."""
        try:
            return self._keys.get_nowait()
        except queue.Empty:
            return None

    def _read(self) -> None:
        with contextlib.suppress(OSError, ValueError):  # closed: no more keys
            while char := sys.stdin.read(1):
                if not char.isspace():
                    self._keys.put(char.lower())

    def _read_windows(self) -> None:
        import msvcrt  # noqa: PLC0415

        while True:
            self._keys.put(msvcrt.getwch().lower())  # type: ignore[attr-defined, unused-ignore] # pyright: ignore

    @contextlib.contextmanager
    def listen(self) -> Iterator[Keys]:
        """Read the keys until the end of the `with`, then give the terminal back as it was."""
        restore = None
        if sys.stdin is None or sys.stdin.closed:
            yield self
            return
        read = self._read
        if sys.stdin.isatty():
            if sys.platform == "win32":
                read = self._read_windows
            else:
                import os  # noqa: PLC0415
                import termios  # noqa: PLC0415
                import tty  # noqa: PLC0415

                fd = sys.stdin.fileno()
                # in the background (`dev &`), reading the terminal would stop us
                if os.tcgetpgrp(fd) != os.getpgrp():
                    yield self
                    return
                saved = termios.tcgetattr(fd)
                tty.setcbreak(fd, termios.TCSANOW)  # Ctrl+C still works

                def restore() -> None:
                    termios.tcsetattr(fd, termios.TCSANOW, saved)

        self.active = True
        threading.Thread(target=read, daemon=True).start()
        try:
            yield self
        finally:
            if restore is not None:
                restore()


def port_in_use(port: int) -> bool:
    """Whether something listens to `port` on this computer, with IPv4 or IPv6."""
    for host in ("127.0.0.1", "::1"):
        with contextlib.suppress(OSError), socket.create_connection((host, port), 0.3):
            return True
    return False


def move_port(url: str, script: str, port: int) -> tuple[str, str] | None:
    """`url` and `script` with the next free port; `None` if `script` does not name `port`."""
    word = re.compile(rf"(?<!\d){port}(?!\d)")
    if not word.search(script):
        return None
    for free in range(port + 1, port + 100):
        if not port_in_use(free):
            return word.sub(str(free), url), word.sub(str(free), script)
    return None
