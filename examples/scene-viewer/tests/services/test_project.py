"""Projects are kept, apart from the file of the building."""

import shutil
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


def test_a_project_file_has_everything(tmp_path: Path) -> None:
    here = tmp_path / "here"
    here.mkdir()
    (here / "house.udatasmith").write_text("the building")
    (here / "house_Assets/a").mkdir(parents=True)
    (here / "house_Assets/a/wall.udsmesh").write_text("a wall")
    (here / "chair.glb").write_text("a chair")
    mine = Project(
        objects=[
            PlacedObject(kind=f"file:{here / 'chair.glb'}", position=(0, 0, 0), turn=0)
        ],
        hidden=["1x"],
    )
    file = project.save_as(tmp_path / "été.scene", here / "house.udatasmith", mine)
    shutil.rmtree(here)  # on another computer

    building, back = project.open_file(file, tmp_path / "there")
    assert building.read_text() == "the building"
    assert (building.parent / "house_Assets/a/wall.udsmesh").read_text() == "a wall"
    assert Path(back.objects[0].kind.removeprefix("file:")).read_text() == "a chair"
    assert back.hidden == ["1x"]


def test_other_files_are_not_projects(tmp_path: Path) -> None:
    (tmp_path / "a.scene").write_text("no")
    with pytest.raises(SceneError, match="not a project"):
        project.open_file(tmp_path / "a.scene", tmp_path)


def test_old_projects_have_one_size() -> None:
    old = {"kind": "tree", "position": (0, 0, 0), "turn": 0, "size": 1.2}
    assert PlacedObject.model_validate(old).size == (1.2, 1.2, 1.2)


def test_the_last_building_is_opened_again(tmp_path: Path) -> None:
    data, house = tmp_path / "data", tmp_path / "été.ifc"
    assert project.last(data) is None
    house.touch()
    project.remember(data, str(house))
    assert project.last(data) == house
    assert project.last(data) is None  # not shown since: it may be what stops the app
    project.remember(data, str(house))
    house.unlink()
    assert project.last(data) is None
