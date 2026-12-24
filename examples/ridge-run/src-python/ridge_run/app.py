"""Wiring: the commands, the records file, the window."""

from pathlib import Path

from pytauri_wheel import AppHandle, Manager, run

from ridge_run import db
from ridge_run.api import commands


def setup(app_handle: AppHandle) -> None:
    db.init(Path(Manager.path(app_handle).app_data_dir()) / "records.sqlite")


def main() -> int:
    """Run the game."""
    return run(commands, setup=setup)
