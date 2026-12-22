r"""Log files for pytauri-next apps: Python's `logging` and the frontend, in one file.

Enable it in `app.toml`:

```toml
[plugins.log]
level = "INFO"            # of the root logger
# dir = "/custom/dir"     # default: the app's log directory
```

or in code: `Log(level="DEBUG", app_config=...).install(commands)`.

The file is `<app log dir>/app.log` (macOS `~/Library/Logs/<identifier>/`, Linux
`~/.local/share/<identifier>/logs/`, Windows `%LOCALAPPDATA%\\<identifier>\\logs\\`),
rotated at `max_bytes`. The frontend writes with `log:write` and reads the end of the
file with `log:tail`.
"""

import logging
import os
import sys
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Literal, Optional, Union

from anyio import to_thread
from pydantic import BaseModel

from pytauri_utils.plugin import Plugin

__all__ = ["Log", "LogLine", "Tail", "app_log_dir"]

_HANDLER_NAME = "pytauri-next-log"

Level = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def app_log_dir(identifier: str) -> Path:
    """The OS's log directory of the app `identifier` (like Tauri's `app_log_dir`)."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / identifier
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / identifier / "logs"
    data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data) / identifier / "logs"


class LogLine(BaseModel):
    """Body of `log:write`."""

    message: str
    level: Level = "INFO"


class Tail(BaseModel):
    """Body of `log:tail`."""

    lines: int = 200


class Log(Plugin):
    """A rotating log file for the app's Python code and its frontend."""

    def __init__(
        self,
        name: str = "log",
        *,
        level: Union[Level, int] = "INFO",
        dir: Optional[Union[str, Path]] = None,  # noqa: A002  # the app.toml key
        file: str = "app.log",
        max_bytes: int = 1_000_000,
        backups: int = 3,
        app_config: Optional[dict[str, Any]] = None,
    ) -> None:
        """Create the plugin and start logging to the file.

        Args:
            name: the command prefix.
            level: the level of the root logger.
            dir: where the log files go; default: the app's log directory, from the
                `identifier` of `app_config` (passed by `pytauri_wheel.lib.plugins`).
            file: the log file name.
            max_bytes: rotate the file at this size.
            backups: rotated files to keep (`app.log.1`, ...).
            app_config: the app config (`app.toml`).
        """
        super().__init__(name)
        if dir is not None:
            directory = Path(dir)
        elif app_config and app_config.get("identifier"):
            directory = app_log_dir(str(app_config["identifier"]))
        else:
            raise ValueError("Log needs `dir` or an app config with an `identifier`")
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / file
        """The current log file."""
        root = logging.getLogger()
        # hot reload creates the plugin again: one handler only
        for handler in [h for h in root.handlers if h.get_name() == _HANDLER_NAME]:
            root.removeHandler(handler)
            handler.close()
        handler = RotatingFileHandler(
            self.path, maxBytes=max_bytes, backupCount=backups, encoding="utf-8"
        )
        handler.set_name(_HANDLER_NAME)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        root.addHandler(handler)
        root.setLevel(level)
        self._frontend = logging.getLogger("frontend")
        self.command("write")(self.write)
        self.command("tail")(self.tail)

    async def write(self, body: LogLine) -> None:
        """`log:write`: log a frontend message (logger `frontend`)."""
        self._frontend.log(_LEVELS[body.level], body.message)

    async def tail(self, body: Tail) -> list[str]:
        """`log:tail`: the last `lines` lines of the log file."""

        def read() -> list[str]:
            with self.path.open(encoding="utf-8", errors="replace") as f:
                return [
                    line.rstrip("\n") for line in deque(f, maxlen=max(body.lines, 0))
                ]

        return await to_thread.run_sync(read)
