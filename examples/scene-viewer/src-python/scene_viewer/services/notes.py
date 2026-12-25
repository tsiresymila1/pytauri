"""What is written on the plans, kept at the end of an IFC file as a comment: other programs
do not see it, and it goes where the file goes."""

import json
from pathlib import Path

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


def write(file: Path, notes: list[Note]) -> None:
    if not notes:
        return
    text = json.dumps([n.model_dump() for n in notes])
    # nothing in it may end the comment
    safe = text.replace("*", "\\u002a").encode("ascii")
    with file.open("ab") as out:
        out.write(b"\n" + START + safe + END + b"\n")


def read(file: Path) -> list[Note]:
    with file.open("rb") as opened:
        opened.seek(0, 2)
        opened.seek(max(0, opened.tell() - LARGEST))
        end = opened.read()
    _, found, rest = end.rpartition(START)
    if not found:
        return []
    try:
        return _Notes.validate_json(rest.partition(END)[0])
    except ValidationError:
        return []
