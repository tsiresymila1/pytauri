"""The commands, called the way the page calls them."""

from pathlib import Path

import pytest
from pytauri.ipc import InvokeException
from pytauri_wheel import Commands
from pytauri_wheel.testing import invoke
from ridge_run import db


def test_only_a_faster_lap_replaces_the_record(
    commands: Commands, tmp_path: Path
) -> None:
    db.init(tmp_path / "r.sqlite")
    lap = {"seed": 3, "time_ms": 90_000, "ghost": [0.0, 1.0, 2.0, 0.5]}
    assert invoke(commands, "record_get", {"seed": 3}) is None
    assert invoke(commands, "record_save", lap) is True
    assert invoke(commands, "record_save", {**lap, "time_ms": 95_000}) is False
    assert invoke(commands, "record_save", {**lap, "time_ms": 80_000}) is True
    assert invoke(commands, "record_get", {"seed": 3})["time_ms"] == 80_000
    assert invoke(commands, "record_get", {"seed": 3, "traffic": True}) is None
    assert invoke(commands, "record_save", {**lap, "traffic": True}) is True
    assert invoke(commands, "record_get", {"seed": 3})["time_ms"] == 80_000
    assert invoke(commands, "record_get", {"seed": 3, "difficulty": "easy"}) is None
    assert invoke(commands, "record_save", {**lap, "difficulty": "easy"}) is True
    assert invoke(commands, "record_get", {"seed": 3})["time_ms"] == 80_000
    with pytest.raises(InvokeException, match="not possible"):
        invoke(commands, "record_save", {**lap, "time_ms": 0})
