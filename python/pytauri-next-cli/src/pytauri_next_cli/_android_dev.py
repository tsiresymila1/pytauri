"""On-device side of `pytauri-next android dev`. Not a public API.

`android dev` copies this file to `files/dev/main.py` in the app's private storage, next to:

- `env.json`: the environment of `_runner` (entry point, dev server URL)
- `pytauri_next_cli/`: `_runner`, the same hot reload as `pytauri-next dev`
- the app's package: imported from here instead of the one in the APK
- `changes`: one JSON array of changed files per line, appended by the CLI after it has
  copied them. A file, not a socket: only `adb run-as` can write there.

A debug build of the Android host runs `main.py` when it exists; a release build never does.
"""

from __future__ import annotations

import ctypes
import importlib.util
import json
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path


class Changes:
    """The lines appended to `path`, for `_runner`, which reads them from `sys.stdin`."""

    def __init__(self, path: Path, *, interval: float = 0.1) -> None:
        self.path = path
        self.interval = interval

    def __iter__(self) -> Iterator[str]:
        """Yield each complete line, its paths made absolute; never ends."""
        pending = ""
        with self.path.open(encoding="utf-8") as file:
            while True:
                pending += file.readline()
                if not pending.endswith("\n"):
                    time.sleep(self.interval)
                    continue
                message = json.loads(pending)
                pending = ""
                if isinstance(message, dict):  # an error in the code, to show
                    yield json.dumps(message)
                    continue
                paths = [self.path.parent / p for p in message]
                for path in paths:
                    # a cached .pyc is valid for the same size and second: two quick
                    # edits would reload the first one
                    cached = Path(importlib.util.cache_from_source(str(path)))
                    cached.unlink(missing_ok=True)
                yield json.dumps([str(p) for p in paths])


def load_libraries(directory: Path) -> None:
    """Load the libraries that the packages in `directory` share (`opt/lib/*.so`).

    In an APK, Android finds them by their names; here, only if they are loaded already.
    """
    left = sorted(directory.glob("opt/lib/*.so"))
    for _ in range(len(left)):  # some need the others
        for path in list(left):
            try:
                ctypes.CDLL(str(path), mode=ctypes.RTLD_GLOBAL)
                left.remove(path)
            except OSError as e:
                error = e
        if not left:
            return
    if left:
        print(f"{left[0].name}: {error}", file=sys.stderr)


def main() -> int:
    """Run the app from `files/dev`, hot reloading what the CLI copies there."""
    root = Path(__file__).resolve().parent
    os.environ.update(json.loads((root / "env.json").read_text("utf-8")))
    os.chdir(root)
    # the packages added since the APK was built, before those in it
    sys.path[:0] = [str(root), str(root.parent / "dev-site")]
    load_libraries(root.parent / "dev-site")
    changes = root / "changes"
    changes.touch()
    sys.stdin = Changes(changes)  # type: ignore[assignment] # pyright: ignore[reportAttributeAccessIssue]
    from pytauri_next_cli import _runner  # noqa: PLC0415

    return _runner.main()


if __name__ == "__main__":
    sys.exit(main())
