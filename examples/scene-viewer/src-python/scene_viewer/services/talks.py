"""The conversations of the chat, kept from one time to the next: a file for each."""

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from scene_viewer.errors import SceneError

MOST = 200  # conversations: the oldest go


class Kept(BaseModel):
    id: str = Field(pattern=r"^[\w-]{1,64}$")  # it names a file
    title: str
    assistant: str
    session: str | None = None  # to go on with it
    said: list[dict[str, Any]] = []  # as the page shows it


class Line(BaseModel):
    """In the list."""

    id: str
    title: str
    assistant: str
    when: datetime


def keep(folder: Path, talk: Kept) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"{talk.id}.json"
    part = file.with_suffix(".part")
    part.write_text(talk.model_dump_json(), "utf-8")
    part.replace(file)
    for old in _files(folder)[MOST:]:
        old.unlink(missing_ok=True)


def listed(folder: Path) -> list[Line]:
    lines = []
    for file in _files(folder):
        try:
            talk = Kept.model_validate_json(file.read_text("utf-8"))
        except (OSError, ValidationError):
            continue
        when = datetime.fromtimestamp(file.stat().st_mtime, UTC)
        lines.append(
            Line(id=talk.id, title=talk.title, assistant=talk.assistant, when=when)
        )
    return lines


def read(folder: Path, name: str) -> Kept:
    try:
        return Kept.model_validate_json(_file(folder, name).read_text("utf-8"))
    except (OSError, ValidationError):
        raise SceneError("this conversation is not there any more") from None


def forget(folder: Path, name: str) -> None:
    _file(folder, name).unlink(missing_ok=True)


def _file(folder: Path, name: str) -> Path:
    if not re.fullmatch(r"[\w-]{1,64}", name):
        raise SceneError("not a conversation")
    return folder / f"{name}.json"


def _files(folder: Path) -> list[Path]:
    """The latest first."""
    return sorted(folder.glob("*.json"), key=lambda f: -f.stat().st_mtime)
