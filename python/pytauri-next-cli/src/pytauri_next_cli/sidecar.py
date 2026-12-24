"""Sidecars: external binaries shipped next to the app, like Tauri's `bundle.externalBin`.

```toml
[bundle]
externalBin = ["binaries/node", "binaries/ffmpeg"]
```

Each entry needs a file `<entry>-<target-triple>[.exe]` (`binaries/node-aarch64-apple-darwin`)
under the app config directory. The bundler copies it next to the app's executable
without the triple (`node`, `node.exe`), where Tauri's shell plugin looks for it
(`Command.sidecar("binaries/node")`).
"""

from __future__ import annotations

import platform
import shutil
import sys
from pathlib import Path
from typing import Any

__all__ = ["SidecarError", "external_bins", "place", "target_triple"]


class SidecarError(Exception):
    """A declared sidecar is missing; the message says which file to add."""


def target_triple() -> str:
    """The Rust target triple of this machine (what `rustc -Vv` calls `host`)."""
    machine = platform.machine().lower()
    arch = {"arm64": "aarch64", "amd64": "x86_64"}.get(machine, machine)
    if sys.platform == "darwin":
        return f"{arch}-apple-darwin"
    if sys.platform == "win32":
        return f"{arch}-pc-windows-msvc"
    return f"{arch}-unknown-linux-gnu"


def external_bins(config: dict[str, Any], base: Path) -> list[tuple[Path, str]]:
    """`(source, name next to the executable)` for each `bundle.externalBin` entry."""
    exe = ".exe" if sys.platform == "win32" else ""
    triples = [target_triple()]
    if sys.platform == "darwin":
        triples.append("universal-apple-darwin")  # a universal binary runs on both
    found: list[tuple[Path, str]] = []
    for entry in config.get("bundle", {}).get("externalBin", []):
        candidates = [base / f"{entry}-{t}{exe}" for t in triples]
        src = next((c for c in candidates if c.is_file()), None)
        if src is None:
            raise SidecarError(f"sidecar not found: {candidates[0]}")
        found.append((src, f"{Path(entry).name}{exe}"))
    return found


def place(
    bins: list[tuple[Path, str]], dest: Path, *, link: bool = False
) -> list[Path]:
    """Copy (or, for `dev`, link) the sidecars into `dest`; returns the new paths."""
    dest.mkdir(parents=True, exist_ok=True)
    placed: list[Path] = []
    for src, name in bins:
        target = dest / name
        target.unlink(missing_ok=True)
        if link and sys.platform != "win32":  # symlinks need a privilege on Windows
            target.symlink_to(src.resolve())
        else:
            shutil.copy2(src, target)
            target.chmod(target.stat().st_mode | 0o111)
        placed.append(target)
    return placed
