"""Reading a skill does not open the rest of the computer."""

from pathlib import Path

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services import skills
from scene_viewer.services.assistants import SKILL, workplace

REPOSITORY = Path(__file__).parents[4] / "skills/scene-viewer"


@pytest.fixture
def skill(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    folder = tmp_path / "skills/plans"
    (folder / "references").mkdir(parents=True)
    (folder / "SKILL.md").write_text("Été", "utf-8")
    (folder / "references/a.md").write_text("more", "utf-8")
    (tmp_path / "secret").write_text("no", "utf-8")
    return folder


def test_the_files_of_a_skill(skill: Path) -> None:
    assert skills.read(skill / "SKILL.md") == "Été"
    assert skills.read(skill / "references/a.md") == "more"


@pytest.mark.parametrize("path", ["../../secret", "link", "../../nothing"])
def test_nothing_else(skill: Path, path: str) -> None:
    if path == "link":
        try:
            (skill / path).symlink_to(skill.parents[1] / "secret")
        except OSError:
            pytest.skip("no links here")
    with pytest.raises(SceneError):
        skills.read(skill / path)


def test_a_skill_in_the_home_folder_opens_nothing(skill: Path) -> None:
    home = skill.parents[1]
    (home / "SKILL.md").write_text("", "utf-8")
    with pytest.raises(SceneError):
        skills.read(home / "secret")


def test_ours_is_where_agents_look(tmp_path: Path) -> None:
    here = workplace(tmp_path)
    for place in (".agents", ".claude"):
        assert (here / place / "skills/scene-viewer/references/design.md").is_file()


@pytest.mark.skipif(not REPOSITORY.is_dir(), reason="not in the repository")
def test_the_two_copies_are_the_same() -> None:
    files = {p.relative_to(REPOSITORY) for p in REPOSITORY.rglob("*.md")}
    assert files == {p.relative_to(SKILL) for p in SKILL.rglob("*.md")}
    for file in files:
        assert (SKILL / file).read_text("utf-8") == (REPOSITORY / file).read_text(
            "utf-8"
        )
