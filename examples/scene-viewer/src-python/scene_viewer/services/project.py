"""What was changed in a building and added to it. Its file is never changed.

Kept by itself for each building, or saved as a `.scene` file that also has the building.
"""

import contextlib
import hashlib
import json
import zipfile
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ValidationError

from scene_viewer.errors import SceneError

SUFFIX = ".scene"
MOST = 4 << 30  # bytes: a `.scene` that says it is larger is not one of ours
CONTENT = "project.json"
LAST = "last.txt"  # the building that was open, for the next time

Point = tuple[float, float, float]
Size = Annotated[
    Point,
    # one number until version 0.2
    BeforeValidator(lambda v: (v, v, v) if isinstance(v, int | float) else v),
]


class PlacedObject(BaseModel):
    kind: str  # its name in the library, or "file:" and a path
    position: Point
    turn: float  # radians
    size: Size = (1, 1, 1)
    power: float = 1  # of a lamp
    warmth: float = 3000
    way: list[Point] = []  # where it goes, by itself


class Paint(BaseModel):
    material: str  # what it covers: the material of the file...
    guid: str  # ...on this element
    finish: str


class Reshaped(BaseModel):
    guid: str
    move: Point
    turn: float
    size: Point


class View(BaseModel):
    position: Point
    target: Point
    hour: float
    seconds: float = 4  # until the next one


class Weather(BaseModel):
    kind: str = "clear"
    strength: float = 0.6
    ground: str = "grass"  # or "sand"


class Project(BaseModel):
    objects: list[PlacedObject] = []
    paints: list[Paint] = []
    hidden: list[str] = []
    reshaped: list[Reshaped] = []
    views: list[View] = []
    weather: Weather = Weather()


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


def remember(data: Path, source: str) -> None:
    """It is what the app opens the next time."""
    with contextlib.suppress(OSError):  # not worth an error
        data.mkdir(parents=True, exist_ok=True)
        (data / LAST).write_text(source, "utf-8")


def last(data: Path) -> Path | None:
    """The building that was open, if it is still there. It is forgotten until it is shown
    again: one that the app cannot open does not come back each time."""
    try:
        path = Path((data / LAST).read_text("utf-8"))
        (data / LAST).unlink()
    except (OSError, ValueError):
        return None
    return path if path.is_file() else None


def save_as(path: Path, source: Path, project: Project) -> Path:
    """One file with all that is needed: the building, the models of the user, the changes."""
    path = path.with_suffix(SUFFIX)
    draft = path.with_name(path.name + ".tmp")
    try:
        with zipfile.ZipFile(draft, "w", zipfile.ZIP_DEFLATED) as out:
            for file in _belongings(source):
                out.write(file, Path("building") / file.relative_to(source.parent))
            objects = []
            for i, item in enumerate(project.objects):
                kind = item.kind
                if kind.startswith("file:"):
                    model = Path(kind.removeprefix("file:"))
                    kind = f"file:objects/{i}/{model.name}"
                    out.write(model, kind.removeprefix("file:"))
                objects.append(item.model_copy(update={"kind": kind}))
            content = project.model_copy(update={"objects": objects})
            head = {"building": source.name, "project": content.model_dump()}
            out.writestr(CONTENT, json.dumps(head))
        draft.replace(path)
    except OSError as e:
        draft.unlink(missing_ok=True)
        raise SceneError(f"cannot save the project: {e.strerror}") from None
    return path


def open_file(path: Path, folder: Path) -> tuple[Path, Project]:
    """Unpack a `.scene` in `folder`. Returns the file of the building and the changes."""
    name = f"{path.resolve()}|{path.stat().st_mtime_ns}"
    into = folder / hashlib.sha1(name.encode()).hexdigest()[:16]
    try:
        with zipfile.ZipFile(path) as file:
            if sum(i.file_size for i in file.infolist()) > MOST:
                raise SceneError(f"{path.name} is too large")
            head: dict[str, Any] = json.loads(file.read(CONTENT))
            file.extractall(into)  # keeps to the folder, whatever the names say
        building = into / "building" / Path(head["building"]).name
        project = Project.model_validate(head["project"])
    except (OSError, zipfile.BadZipFile, ValueError, KeyError, TypeError):
        raise SceneError(f"{path.name} is not a project, or it is damaged") from None
    for item in project.objects:
        if item.kind.startswith("file:"):
            model = (into / item.kind.removeprefix("file:")).resolve()
            if not model.is_relative_to(into.resolve()):
                raise SceneError(f"{path.name} is not a project, or it is damaged")
            item.kind = f"file:{model}"
    return building, project


def _belongings(source: Path) -> list[Path]:
    """The file, and the folder that a Datasmith export needs beside it."""
    assets = source.with_name(source.stem + "_Assets")
    if source.suffix.lower() != ".udatasmith" or not assets.is_dir():
        return [source]
    return [source, *(f for f in sorted(assets.rglob("*")) if f.is_file())]
