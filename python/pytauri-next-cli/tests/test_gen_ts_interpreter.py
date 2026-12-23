"""`build` runs `gen-ts` with the project's own interpreter (where the app is installed)."""

import sys
from pathlib import Path

from pytauri_next_cli import cli


def test_uses_project_venv_when_present(tmp_path: Path) -> None:
    py = tmp_path / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.write_text("", "utf-8")
    assert cli._project_interpreter(tmp_path) == str(py)  # pyright: ignore[reportPrivateUsage]


def test_falls_back_to_this_interpreter(tmp_path: Path) -> None:
    assert cli._project_interpreter(tmp_path) == sys.executable  # pyright: ignore[reportPrivateUsage]
