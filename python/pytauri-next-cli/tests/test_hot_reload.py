import importlib
import sys
from pathlib import Path

import pytest
from pytauri_next_cli._runner import hot_reload


def test_a_module_keeps_its_state_through_hot_reload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "stateful_mod.py"
    code = """
connection = None


def __hot_reload__(previous):
    global connection
    connection = previous["connection"]
"""
    path.write_text(code)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    mod = importlib.import_module("stateful_mod")
    try:
        mod.connection = opened = object()
        path.write_text(code + "NEW = 1\n")
        assert hot_reload([path], ()) == ["stateful_mod"]
        assert mod.NEW == 1
        assert mod.connection is opened
    finally:
        del sys.modules["stateful_mod"]
