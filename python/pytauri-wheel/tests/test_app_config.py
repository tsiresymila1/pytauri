"""`app.toml` (pytauri_wheel.lib) and the Store plugin (pytauri_utils.store)."""

import json
import logging
import sys
from pathlib import Path

import anyio
import pytest
from pytauri import Commands
from pytauri.ipc import InvokeException
from pytauri_utils.keyring import Keyring, Secret, SecretKey
from pytauri_utils.log import Log, LogLine, Tail, app_log_dir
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
    for bad in (
        "../x.json",
        "/tmp/x.json",
        "x.txt",
        "C:/x.json",
        "\\\\server\\x.json",
        "a/../../x.json",
    ):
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


def test_log_and_keyring_plugins(tmp_path: Path) -> None:
    logs = tmp_path / "logs"
    src = _project(
        tmp_path,
        'identifier = "com.example.t"\n'
        f'[plugins.log]\ndir = "{logs.as_posix()}"\nlevel = "DEBUG"\n'
        "[plugins.keyring]\n",
    )
    commands = Commands(experimental_gen_ts=True)
    lib.plugins(src, commands)
    assert {"log:write", "log:tail", "keyring:get", "keyring:set"} <= set(commands)

    log = Log(dir=logs, level="DEBUG")  # the handler is replaced, not added twice
    logging.getLogger("pytauri-next-test").debug("from python")
    anyio.run(log.write, LogLine(message="from the frontend", level="WARNING"))
    lines = anyio.run(log.tail, Tail(lines=10))
    assert any(line.endswith("DEBUG pytauri-next-test: from python") for line in lines)
    assert any(line.endswith("WARNING frontend: from the frontend") for line in lines)
    assert app_log_dir("com.x").name in {"com.x", "logs"}

    keyring = Keyring(app_config={"identifier": "com.pytauri-next.test"})
    assert keyring.service == "com.pytauri-next.test"
    with pytest.raises(ValueError, match="identifier"):
        Keyring()
    if sys.platform == "darwin":  # the real OS keychain
        anyio.run(keyring.set, Secret(key="token", value="s3cret"))
        assert anyio.run(keyring.get, SecretKey(key="token")) == "s3cret"
        assert anyio.run(keyring.delete, SecretKey(key="token")) is True
        assert anyio.run(keyring.get, SecretKey(key="token")) is None
        assert anyio.run(keyring.delete, SecretKey(key="token")) is False


def test_app_commands(tmp_path: Path) -> None:
    data = tmp_path / "data"
    src = _project(
        tmp_path, f'[plugins.dialog]\n[plugins.store]\nbase_dir = "{data.as_posix()}"\n'
    )
    commands = lib.Commands(src)
    assert commands.app_dir == src
    assert len(commands.native_plugins) == 1  # dialog, for `run`
    assert "store:get" in commands  # the Python plugin's commands
    assert "store:get" in (commands._experimental_gen_ts or {})  # pyright: ignore[reportPrivateUsage]
    # without `app_dir`: the directory of the module creating the commands
    assert lib.Commands().app_dir == Path(__file__).parent.absolute()


def test_devtools_only_in_dev(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = _project(
        tmp_path,
        'identifier = "com.example.t"\n'
        '[[app.windows]]\ntitle = "a"\n'
        '[[app.windows]]\ntitle = "b"\ndevtools = true\n',
    )
    app_config = lib.load_app_config(src) or {}
    monkeypatch.delenv("PYTAURI_NEXT_DEV", raising=False)
    windows = lib._tauri_config(src, app_config)["app"]["windows"]  # pyright: ignore[reportPrivateUsage]
    assert [w["devtools"] for w in windows] == [False, True]  # an explicit value wins
    monkeypatch.setenv("PYTAURI_NEXT_DEV", "1")
    windows = lib._tauri_config(src, app_config)["app"]["windows"]  # pyright: ignore[reportPrivateUsage]
    assert [w["devtools"] for w in windows] == [True, True]


def test_single_instance_first(tmp_path: Path) -> None:
    src = _project(tmp_path, "[plugins.dialog]\n[plugins.single-instance]\n")
    app_config = lib.load_app_config(src) or {}
    native, _ = lib._enabled(app_config)  # pyright: ignore[reportPrivateUsage]
    assert native == ["single-instance", "dialog"]  # registered first
    assert len(lib.plugins(src)) == 2
    config = lib._tauri_config(src, app_config)  # pyright: ignore[reportPrivateUsage]
    assert config["app"]["security"]["capabilities"][-1]["permissions"] == [
        "dialog:default"  # single-instance has no permissions
    ]


@pytest.mark.parametrize(
    ("path", "leaves"),
    [
        ("sub/x.json", False),
        ("x.json", False),
        ("/x.json", True),
        ("C:/x.json", True),
        ("C:x.json", True),
        ("\\\\server\\share\\x.json", True),
        ("a/../../x.json", True),
        ("a\\..\\..\\x.json", True),
    ],
)
def test_frontend_paths_stay_inside(path: str, leaves: bool) -> None:
    from pytauri_utils._paths import leaves_directory  # noqa: PLC0415

    assert leaves_directory(path) is leaves


def test_window_command_rules() -> None:
    from types import SimpleNamespace  # noqa: PLC0415

    rules = lib._command_rules(  # pyright: ignore[reportPrivateUsage]
        {"commands": {"windows": {"settings": ["get_settings", "store:*"], "*": []}}}
    )

    def denied(label: str, command: str) -> object:
        invoke = SimpleNamespace(webview_label=label, command=command)
        return lib._denied(rules, invoke)  # pyright: ignore[reportPrivateUsage, reportArgumentType]

    assert denied("settings", "get_settings") is None
    assert denied("settings", "store:get") is None
    assert "may not call `delete_all`" in str(denied("settings", "delete_all"))
    assert denied("other", "greet") is not None  # "*": nothing
    # no rules: every window calls every command; an older extension: no check
    assert lib._denied({}, SimpleNamespace(webview_label="x", command="y")) is None  # pyright: ignore[reportPrivateUsage, reportArgumentType]
    assert lib._denied(rules, SimpleNamespace(command="y")) is None  # pyright: ignore[reportPrivateUsage, reportArgumentType]
    with pytest.raises(ValueError, match="commands.windows"):
        lib._command_rules({"commands": {"windows": {"main": "greet"}}})  # pyright: ignore[reportPrivateUsage]
    config = lib._tauri_config(
        Path("."), {"commands": {"windows": {}}, "identifier": "x"}
    )  # pyright: ignore[reportPrivateUsage]
    assert "commands" not in config


def test_windows_without_python(tmp_path: Path) -> None:
    src = _project(
        tmp_path, '[[app.windows]]\ntitle = "a"\n[[app.windows]]\nlabel = "settings"\n'
    )
    (src / "capabilities").mkdir(exist_ok=True)
    (src / "capabilities" / "default.toml").write_text(
        'identifier = "default"\nwindows = ["main"]\npermissions = ["pytauri-next:default"]\n',
        "utf-8",
    )
    config = lib.load_app_config(src) or {}
    assert lib._windows_without_python(src, config) == ["settings"]  # pyright: ignore[reportPrivateUsage]


def test_sidecar_path() -> None:
    assert lib.sidecar_path("binaries/node").parent == Path(sys.executable).parent
    assert lib.sidecar_path("binaries/node").stem == "node"
