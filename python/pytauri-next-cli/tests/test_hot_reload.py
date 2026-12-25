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


def test_a_module_registers_its_commands_again_in_a_shared_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "shared_registry.py").write_text(
        """
from collections import UserDict, namedtuple

Command = namedtuple("Command", "handler")


class Registry(UserDict):
    def command(self, function):
        if function.__name__ in self:
            raise ValueError("already exists")
        self[function.__name__] = Command(function)
        return function


commands = Registry()
other = Registry(kept=Command(print))
"""
    )
    path = tmp_path / "shared_api.py"
    code = """
from shared_registry import commands


@commands.command
def greet():
    return "v1"
"""
    path.write_text(code)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    importlib.import_module("shared_api")
    registry = sys.modules["shared_registry"]
    types = (registry.Registry,)
    try:
        path.write_text(code.replace("v1", "v2"))
        hot_reload([path], types)
        assert registry.commands["greet"].handler() == "v2"

        path.write_text(code.replace("v1", "v3") + "raise RuntimeError\n")
        with pytest.raises(RuntimeError):
            hot_reload([path], types)
        assert registry.commands["greet"].handler() == "v2"  # still the working code

        path.write_text(code.replace("greet", "hello"))
        hot_reload([path], types)
        assert list(registry.commands) == ["hello"]  # renamed: the old name is gone
        assert list(registry.other) == ["kept"]
    finally:
        del sys.modules["shared_api"], sys.modules["shared_registry"]
