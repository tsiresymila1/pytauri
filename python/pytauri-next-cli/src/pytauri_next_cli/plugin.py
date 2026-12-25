"""`pytauri-next plugin new`: a Python plugin for pytauri-next apps.

A Python plugin is a package that declares a `pytauri_next.plugins` entry point. The app
enables it with `[plugins.<name>]` in `app.toml`, and its commands are called from the
frontend as `pyInvoke("<name>:<command>")` (typed by `pytauri-next gen-ts`).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

__all__ = ["PluginError", "new_plugin"]

_NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
_TEMPLATES = Path(__file__).parent / "templates"


class PluginError(Exception):
    """The plugin could not be created; the message says why."""


def _class_name(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("-")) + "Plugin"


def new_plugin(
    name: str,
    directory: Path | None = None,
    *,
    mobile: bool = False,
    force: bool = False,
) -> Path:
    """Create a plugin project `directory` (default `pytauri-<name>`); returns its path.

    `mobile`: with a side in Kotlin and one in Swift, for what only the phones' own API gives.
    """
    if not _NAME.fullmatch(name):
        raise PluginError(
            f"invalid plugin name {name!r}: use lowercase letters, digits and single '-' between them"
        )
    dest = directory or Path.cwd() / f"pytauri-{name}"
    if dest.exists() and any(dest.iterdir()) and not force:
        raise PluginError(f"{dest} is not empty (use --force to write into it)")
    package = name.replace("-", "_")
    values = {
        "name": name,
        "package": package,
        "class": _class_name(name),
    }
    for template in ("plugin", "plugin-mobile") if mobile else ("plugin",):
        _copy(_TEMPLATES / template, dest, values)
    return dest


def _copy(template: Path, dest: Path, values: dict[str, str]) -> None:
    for src in sorted(template.rglob("*")):
        if src.is_dir() or "__pycache__" in src.parts:
            continue
        rel = src.relative_to(template).as_posix()
        for key in ("package", "class"):
            rel = rel.replace(f"__{key}__", values[key])
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".tmpl":
            text = src.read_text("utf-8")
            for key, value in values.items():
                text = text.replace("{{" + key + "}}", value)
            target = target.with_suffix("")
            target.write_text(text, "utf-8")
        else:
            shutil.copyfile(src, target)
