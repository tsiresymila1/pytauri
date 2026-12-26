"""What is written on the plans, kept at the end of an IFC file as a comment: other programs
do not see it, and it goes where the file goes."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, TypeAdapter, ValidationError

START = b"/* scene-viewer notes: "
END = b" */"
LARGEST = 2_000_000  # bytes


class Note(BaseModel):
    text: str
    floor: float  # metres
    x: float
    y: float


_Notes = TypeAdapter(list[Note])
T = TypeVar("T")


def write(file: Path, notes: list[Note]) -> None:
    keep(file, START, notes)


def read(file: Path) -> list[Note]:
    return kept(file, START, _Notes)


def keep(file: Path, start: bytes, values: Sequence[BaseModel]) -> None:
    """`start`: opens the comment, and says what is in it."""
    if not values:
        return
    text = json.dumps([v.model_dump() for v in values])
    # nothing in it may end the comment
    safe = text.replace("*", "\\u002a").encode("ascii")
    with file.open("ab") as out:
        out.write(b"\n" + start + safe + END + b"\n")


def kept(file: Path, start: bytes, kind: TypeAdapter[list[T]]) -> list[T]:
    with file.open("rb") as opened:
        opened.seek(0, 2)
        opened.seek(max(0, opened.tell() - LARGEST))
        end = opened.read()
    _, found, rest = end.rpartition(start)
    if not found:
        return []
    try:
        return kind.validate_json(rest.partition(END)[0])
    except ValidationError:
        return []
