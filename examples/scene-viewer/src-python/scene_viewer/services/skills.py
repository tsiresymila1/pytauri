"""The files of the skills of the user, for agents that have no other way to read them."""

from pathlib import Path

from scene_viewer.errors import SceneError

MARK = "SKILL.md"
LARGEST = 400_000  # bytes


def read(path: Path) -> str:
    """A file is given only if it is in the folder of a skill, links followed."""
    try:
        file = path.expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        raise SceneError(f"there is no file {path}") from None
    if not file.is_file() or not _in_a_skill(file):
        raise SceneError("only the files of a skill can be read")
    if file.stat().st_size > LARGEST:
        raise SceneError("this file is too large")
    try:
        return file.read_text("utf-8")
    except UnicodeDecodeError:
        raise SceneError("this file is not a text") from None


def _in_a_skill(file: Path) -> bool:
    home = Path.home().resolve()
    for folder in file.parents:
        if folder == home or folder in home.parents:
            return False  # a SKILL.md there would open everything
        if (folder / MARK).is_file():
            return True
    return False
