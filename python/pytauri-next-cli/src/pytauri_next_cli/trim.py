"""Measure which standard-library and site-packages files a run never loads.

Use it from the app's e2e run (inside the bundled Python): call `loaded_files()` at the end of
the run, then `report()` with the root of the bundled Python. It only measures: it deletes nothing.
A module that is never loaded in one run may still be needed (lazy imports, other platforms),
so removing files stays a decision for the app's author.
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Report:
    """Bytes on disk under `root`, split into loaded and never-loaded files."""

    total: int
    loaded: int
    unused: int
    unused_top: dict[str, int]
    """Unused bytes per top-level package (e.g. `email`, `_sqlite3.cpython-314...so`)."""


def loaded_files() -> set[Path]:
    """Source/extension files of every module imported in this process."""
    files: set[Path] = set()
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if file:
            files.add(Path(file).resolve())
    return files


def _top(root: Path, path: Path) -> str:
    rel = path.relative_to(root)
    return rel.parts[0] if len(rel.parts) > 1 else rel.name


def report(root: Path, loaded: Iterable[Path]) -> Report:
    """Compare the files under `root` with `loaded`; `__pycache__` and `.pyc` are ignored."""
    root = root.resolve()
    used = {p.resolve() for p in loaded}
    total = loaded_bytes = 0
    unused_top: dict[str, int] = {}
    for path in root.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        size = path.stat().st_size
        total += size
        if path.resolve() in used:
            loaded_bytes += size
        else:
            top = _top(root, path)
            unused_top[top] = unused_top.get(top, 0) + size
    unused = sum(unused_top.values())
    ranked = dict(sorted(unused_top.items(), key=lambda kv: kv[1], reverse=True))
    return Report(total=total, loaded=loaded_bytes, unused=unused, unused_top=ranked)
