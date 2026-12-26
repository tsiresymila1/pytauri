"""Projects: what the user adds to a building, kept from one time to the next."""

from pathlib import Path

from pydantic import BaseModel
from pytauri_wheel import AppHandle, InvokeException

from scene_viewer.api.scene import data_dir
from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import project
from scene_viewer.services.project import Project


class ProjectOf(BaseModel):
    source: str  # the file of the building


class ProjectIn(ProjectOf):
    project: Project


def _folder(app_handle: AppHandle) -> Path:
    return data_dir(app_handle) / "projects"


class SaveAsIn(ProjectIn):
    path: str


@commands.command()
def project_save_as(body: SaveAsIn) -> str:
    try:
        return str(project.save_as(Path(body.path), Path(body.source), body.project))
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def project_load(body: ProjectOf, app_handle: AppHandle) -> Project:
    if body.source:
        project.remember(data_dir(app_handle), body.source)
    try:
        return project.load(_folder(app_handle), body.source)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def project_save(body: ProjectIn, app_handle: AppHandle) -> None:
    try:
        project.save(_folder(app_handle), body.source, body.project)
    except SceneError as e:
        raise InvokeException(str(e)) from None
