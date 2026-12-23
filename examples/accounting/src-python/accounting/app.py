"""Wiring: the commands, the database at startup, and the window."""

from pathlib import Path

from pytauri_wheel import AppHandle, Manager, run

from accounting import db
from accounting.api import commands


def setup(app_handle: AppHandle) -> None:
    """Open the database in the app data directory (created on first run)."""
    data_dir = Path(Manager.path(app_handle).app_data_dir())
    data_dir.mkdir(parents=True, exist_ok=True)
    db.init(data_dir / "accounting.sqlite")


def main() -> int:
    """Run the app."""
    return run(commands, setup=setup)
