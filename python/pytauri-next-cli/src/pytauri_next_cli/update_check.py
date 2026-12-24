"""`dev` says when a newer pytauri-next is out. Not a public API.

An old CLI in a project's environment silently misses fixes.

One request to PyPI per package and per day, cached; nothing is sent but the request.
Off in CI and with `PYTAURI_NEXT_NO_UPDATE_CHECK=1`. Never fails and never blocks `dev`.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.request import urlopen

PACKAGES = ("pytauri-next-cli", "pytauri-next-wheel")
_DAY = 24 * 3600


def _cache_file() -> Path:
    return Path.home() / ".cache" / "pytauri-next" / "latest.json"


def _number(v: str) -> tuple[int, ...] | None:
    """`1.2.3` as numbers; None for anything else (pre-releases are not compared)."""
    return (
        tuple(map(int, v.split("."))) if re.fullmatch(r"[0-9]+(\.[0-9]+)*", v) else None
    )


def _fetch(package: str) -> str:
    with urlopen(f"https://pypi.org/pypi/{package}/json", timeout=3) as response:
        return str(json.load(response)["info"]["version"])


def _latest(package: str, fetch: Callable[[str], str]) -> str:
    path = _cache_file()
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    entry = cache.get(package)
    if not entry or time.time() - entry["at"] > _DAY:
        entry = cache[package] = {"version": fetch(package), "at": time.time()}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache), encoding="utf-8")
    return str(entry["version"])


def outdated(fetch: Callable[[str], str] = _fetch) -> str | None:
    """The warning for the installed packages that are behind PyPI, or None."""
    behind: dict[str, str] = {}
    for package in PACKAGES:
        try:
            installed = version(package)
            latest = _latest(package, fetch)
        except (PackageNotFoundError, OSError, ValueError, KeyError, TypeError):
            continue  # not installed, offline, or an unexpected answer
        have, new = _number(installed), _number(latest)
        if have and new and have < new:
            behind[package] = f"{package} {installed} -> {latest}"
    if not behind:
        return None
    upgrade = " ".join(f"--upgrade-package {p}" for p in behind)
    return f"newer versions are out ({', '.join(behind.values())}): uv sync {upgrade}"


def check_in_background(log: Callable[[str], None]) -> None:
    """Log `outdated()` from a thread, when there is something to say."""
    if os.environ.get("CI") or os.environ.get("PYTAURI_NEXT_NO_UPDATE_CHECK"):
        return

    def run() -> None:
        message = outdated()
        if message:
            log(message)

    threading.Thread(target=run, daemon=True).start()
