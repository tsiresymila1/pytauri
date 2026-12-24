"""Where the app says how to reach it. Both sides read it here."""

import os
import sys
from pathlib import Path

IDENTIFIER = "com.example.scene-viewer"  # as in app.toml
FILE = "agent.json"


def elsewhere() -> Path | None:
    """For tests: nothing is mixed with the projects of the user."""
    other = os.environ.get("SCENE_VIEWER_DATA")
    return Path(other) if other else None


def data_dir() -> Path:
    """The same as Tauri's `app_data_dir`, for the side that is not in the app."""
    if other := elsewhere():
        return other
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library/Application Support" / IDENTIFIER
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", home / "AppData/Roaming")) / IDENTIFIER
    return Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / IDENTIFIER
