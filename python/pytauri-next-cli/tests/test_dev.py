"""The dev loops: the port of the dev server, the keys, the packages of a device."""

import io
import socket
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from pytauri_next_cli import _android_python, _dev, cli


@pytest.fixture
def busy() -> Any:
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        yield server.getsockname()[1]


def _project(tmp_path: Path, port: int, script: str) -> cli.Project:
    return cli.Project(
        root=tmp_path,
        app="a:main",
        tauri_dir=tmp_path,
        frontend_dir=tmp_path,
        dev_url=f"http://localhost:{port}/",
        before_dev=cli.Command(script, tmp_path, False),
        before_build=None,
        python="3.14",
    )


def test_a_port_that_is_taken_is_replaced_everywhere(tmp_path: Path, busy: int) -> None:
    project = _project(tmp_path, busy, f"npm run dev -- --port {busy} --strictPort")
    moved = cli._free_port(project)
    assert moved.before_dev is not None
    assert moved.dev_url != project.dev_url
    port = str(moved.dev_url).rpartition(":")[2].strip("/")
    assert moved.before_dev.script == f"npm run dev -- --port {port} --strictPort"


def test_a_port_that_cannot_be_replaced_is_an_error(tmp_path: Path, busy: int) -> None:
    with pytest.raises(cli.CliError, match="used by another program"):
        cli._free_port(_project(tmp_path, busy, "npm run dev"))


def test_a_free_port_is_kept(tmp_path: Path) -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
    project = _project(tmp_path, free, "npm run dev")
    assert cli._free_port(project) is project


def test_keys_from_a_pipe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("R\nq\n"))
    with _dev.Keys().listen() as keys:
        time.sleep(0.1)
        assert [keys.pop(), keys.pop(), keys.pop()] == ["r", "q", None]


def test_a_file_that_does_not_parse_is_not_sent(tmp_path: Path) -> None:
    good, bad = tmp_path / "a.py", tmp_path / "b.py"
    good.write_text("x = 1")
    bad.write_text("def (")
    assert not cli._broken([good, tmp_path / "gone.py", tmp_path / "app.toml"])
    assert cli._broken([good, bad])
    config = tmp_path / "app.toml"
    config.write_text("[plugins", "utf-8")
    assert cli._broken([config])


def _dist(site: Path, name: str, *files: str) -> None:
    info = site / f"{name}.dist-info"
    info.mkdir(parents=True)
    (info / "RECORD").write_text("".join(f"{f},sha256=x,1\n" for f in files), "utf-8")
    for file in files:
        (site / file).parent.mkdir(parents=True, exist_ok=True)
        (site / file).write_text("", "utf-8")


@pytest.mark.parametrize("kotlin", [False, True])
def test_only_the_new_packages_go_to_the_device(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kotlin: bool
) -> None:
    installed, out = tmp_path / "apk", tmp_path / "out"
    _dist(installed, "old-1.0", "old/__init__.py")

    def install(requirements: list[str], site: Path, *_: Any, **__: Any) -> None:
        assert requirements == ["new"]
        _dist(site, "old-1.0", "old/__init__.py")
        extra = ["new/android/plugin.toml"] if kotlin else []
        _dist(site, "new-2.0", "new/__init__.py", *extra)

    monkeypatch.setattr(_android_python, "install", install)
    monkeypatch.setattr(_android_python, "compile_bytecode", lambda *_, **__: None)
    added = _android_python.new_packages(
        ["new"],
        installed,
        out,
        _android_python.ABIS["aarch64"],
        env={},
        config=_android_python.Settings(),
        wheels=[],
        pytauri_src=None,
    )
    if kotlin:
        assert added is None  # it is compiled in the APK
        return
    assert added == ["new 2.0"]
    assert sorted(p.name for p in out.iterdir()) == ["new", "new-2.0.dist-info"]
