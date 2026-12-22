"""`app.toml` (pytauri_wheel.lib) and the Store plugin (pytauri_utils.store)."""

import json
from pathlib import Path

import pytest
from pytauri import Commands
from pytauri.ipc import InvokeException
from pytauri_utils.store import Store
from pytauri_wheel import lib


def _project(tmp_path: Path, app_toml: str) -> Path:
    (tmp_path / "app.toml").write_text(app_toml, "utf-8")
    caps = tmp_path / "capabilities"
    caps.mkdir()
    (caps / "default.toml").write_text(
        'identifier = "default"\npermissions = ["core:default"]\n', "utf-8"
    )
    return tmp_path


def test_app_config_plugins_and_capabilities(tmp_path: Path) -> None:
    src = _project(
        tmp_path,
        'identifier = "com.example.t"\n'
        "[plugins.dialog]\n"
        "[plugins.persisted-scope]\n"
        "[plugins.fs]\nrequireLiteralLeadingDot = false\n",
    )
    config = lib._tauri_config(src, lib.load_app_config(src) or {})  # pyright: ignore[reportPrivateUsage]
    # empty tables only enable a plugin, they are not passed as plugin config
    assert config["plugins"] == {"fs": {"requireLiteralLeadingDot": False}}
    assert config["app"]["security"]["capabilities"] == [
        "default",
        {
            "identifier": "app-plugins",
            "windows": ["*"],
            "permissions": ["dialog:default", "fs:default"],
        },
    ]
    assert len(lib.plugins(src)) == 3


def test_app_config_unknown_plugin(tmp_path: Path) -> None:
    src = _project(tmp_path, "[plugins.nope]\n")
    with pytest.raises(ValueError, match="unknown plugins"):
        lib.plugins(src)


def test_no_app_config(tmp_path: Path) -> None:
    assert lib.load_app_config(tmp_path) is None
    assert lib.plugins(tmp_path) == []


def test_merge() -> None:
    merged = lib._merge(  # pyright: ignore[reportPrivateUsage]
        {"build": {"frontendDist": "./frontend", "devUrl": "x"}, "a": 1},
        {"build": {"frontendDist": "http://localhost:1420"}, "a": None},
    )
    assert merged == {"build": {"frontendDist": "http://localhost:1420", "devUrl": "x"}}


def test_store(tmp_path: Path) -> None:
    store = Store(base_dir=tmp_path)
    store.set(None, "settings.json", "theme", "dark")
    store.set(None, "settings.json", "n", [1, {"a": None}])
    assert json.loads((tmp_path / "settings.json").read_text("utf-8")) == {
        "theme": "dark",
        "n": [1, {"a": None}],
    }
    # a new instance reads the file back
    again = Store(base_dir=tmp_path)
    assert again.get(None, "settings.json", "theme") == "dark"
    assert again.delete(None, "settings.json", "theme") is True
    assert again.delete(None, "settings.json", "theme") is False
    assert again.get(None, "settings.json", "theme") is None
    assert sorted(store.commands) == [
        f"store:{c}"
        for c in sorted(("get", "set", "has", "delete", "keys", "entries", "clear"))
    ]
    for bad in ("../x.json", "/tmp/x.json", "x.txt"):
        with pytest.raises(InvokeException):
            store.path(None, bad)


def test_python_plugins(tmp_path: Path) -> None:
    data = tmp_path / "data"
    src = _project(
        tmp_path, f'[plugins.dialog]\n[plugins.store]\nbase_dir = "{data.as_posix()}"\n'
    )
    commands = Commands(experimental_gen_ts=True)
    native = lib.plugins(src, commands)
    assert len(native) == 1  # dialog; store installs commands instead
    assert "store:get" in commands
    assert "store:get" in (commands._experimental_gen_ts or {})  # pyright: ignore[reportPrivateUsage]
    config = lib._tauri_config(src, lib.load_app_config(src) or {})  # pyright: ignore[reportPrivateUsage]
    assert "store" not in config["plugins"]
    assert config["app"]["security"]["capabilities"][-1]["permissions"] == [
        "dialog:default"
    ]
    with pytest.raises(ValueError, match="pass your commands"):
        lib.plugins(src)
