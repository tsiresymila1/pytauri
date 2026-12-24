"""Projects are kept, apart from the file of the building."""

from pathlib import Path

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services import project
from scene_viewer.services.project import Paint, PlacedObject, Project


def test_a_project_comes_back(tmp_path: Path) -> None:
    tree = PlacedObject(kind="tree", position=(1, 0, 2), turn=0.5)
    brick = Paint(material="wood|Larch", guid="1x", finish="brick")
    mine = Project(objects=[tree], paints=[brick])
    project.save(tmp_path / "projects", "/a/house.ifc", mine)
    assert project.load(tmp_path / "projects", "/a/house.ifc") == mine
    assert project.load(tmp_path / "projects", "/b/house.ifc") == Project()


def test_an_empty_project_leaves_no_file(tmp_path: Path) -> None:
    tree = PlacedObject(kind="tree", position=(1, 0, 2), turn=0.5)
    project.save(tmp_path, "a", Project(objects=[tree]))
    project.save(tmp_path, "a", Project())
    assert not list(tmp_path.iterdir())


def test_a_damaged_project_is_said(tmp_path: Path) -> None:
    project.save(
        tmp_path, "a", Project(paints=[Paint(material="", guid="", finish="")])
    )
    next(tmp_path.iterdir()).write_text("{")
    with pytest.raises(SceneError, match="cannot be read"):
        project.load(tmp_path, "a")
