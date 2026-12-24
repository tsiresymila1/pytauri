"""What was added to a building: objects, materials, viewpoints. Its file is never changed."""

import hashlib
from pathlib import Path

from pydantic import BaseModel, ValidationError

from scene_viewer.errors import SceneError

Point = tuple[float, float, float]


class PlacedObject(BaseModel):
    kind: str  # its name in the library, or "file:" and a path
    position: Point
    turn: float  # radians
    size: float = 1


class Paint(BaseModel):
    material: str  # what it covers: the material of the file...
    guid: str  # ...on this element
    finish: str


class View(BaseModel):
    position: Point
    target: Point
    hour: float


class Project(BaseModel):
    objects: list[PlacedObject] = []
    paints: list[Paint] = []
    views: list[View] = []


def _file(folder: Path, source: str) -> Path:
    return folder / f"{hashlib.sha1(source.encode()).hexdigest()[:16]}.json"


def load(folder: Path, source: str) -> Project:
    try:
        return Project.model_validate_json(_file(folder, source).read_bytes())
    except FileNotFoundError:
        return Project()
    except (OSError, ValidationError):
        raise SceneError("what was added to this building cannot be read") from None


def save(folder: Path, source: str, project: Project) -> None:
    file = _file(folder, source)
    if project == Project():
        file.unlink(missing_ok=True)
        return
    try:
        folder.mkdir(parents=True, exist_ok=True)
        draft = file.with_suffix(".tmp")  # never half a file
        draft.write_text(project.model_dump_json(), "utf-8")
        draft.replace(file)
    except OSError as e:
        raise SceneError(f"cannot save the project: {e.strerror}") from None
