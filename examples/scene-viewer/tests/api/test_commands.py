"""The commands, called the way the page calls them.

The scene commands need a real app (its cache directory): `services/` tests cover them.
"""

from pathlib import Path

import pytest
from pytauri.ipc import InvokeException
from pytauri_wheel import Commands
from pytauri_wheel.testing import invoke


def test_export_without_begin(commands: Commands) -> None:
    with pytest.raises(InvokeException, match="no export"):
        invoke(commands, "export_finish")


def test_export_rejects_bad_path(commands: Commands, tmp_path: Path) -> None:
    with pytest.raises(InvokeException, match=".mp4"):
        invoke(commands, "export_begin", {"path": str(tmp_path / "a.gif")})
