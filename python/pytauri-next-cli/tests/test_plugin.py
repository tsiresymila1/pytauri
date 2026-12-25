"""`plugin new`: a Python plugin project with its entry point and a command."""

from pathlib import Path

import pytest
from pytauri_next_cli import android
from pytauri_next_cli.plugin import PluginError, new_plugin


def test_creates_the_project(tmp_path: Path) -> None:
    dest = new_plugin("my-tools", tmp_path / "out")
    pyproject = (dest / "pyproject.toml").read_text("utf-8")
    assert 'name = "pytauri-my-tools"' in pyproject
    assert 'my-tools = "my_tools:MyToolsPlugin"' in pyproject
    assert 'packages = ["src/my_tools"]' in pyproject
    init = (dest / "src" / "my_tools" / "__init__.py").read_text("utf-8")
    assert 'Plugin("my-tools")' in init
    assert '@self._plugin.command("hello")' in init
    assert "{{" not in init  # every placeholder is replaced
    assert (dest / "tests" / "test_plugin.py").is_file()


def test_refuses_bad_name_and_non_empty_directory(tmp_path: Path) -> None:
    with pytest.raises(PluginError, match="invalid plugin name"):
        new_plugin("My Tools", tmp_path / "a")
    dest = tmp_path / "b"
    dest.mkdir()
    (dest / "keep.txt").write_text("x", "utf-8")
    with pytest.raises(PluginError, match="not empty"):
        new_plugin("tools", dest)
    new_plugin("tools", dest, force=True)
    assert (dest / "pyproject.toml").is_file()


def test_android_plugin_has_a_kotlin_side_the_build_finds(tmp_path: Path) -> None:
    dest = new_plugin("my-tools", tmp_path / "out", android=True)
    (found,) = android.find_native(dest)
    assert found.name == "my-tools"
    assert (found.package, found.class_name) == (
        "com.example.my_tools",
        "MyToolsPlugin",
    )
    assert [s.name for s in found.sources] == ["MyToolsPlugin.kt"]
    assert "class MyToolsPlugin(" in found.sources[0].read_text("utf-8")
    assert not [
        p for p in dest.rglob("*") if p.is_file() and "{{" in p.read_text("utf-8")
    ]
