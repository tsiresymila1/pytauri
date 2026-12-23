"""`build --smoke`: the bundled .app must pass the e2e driver's checks."""

from __future__ import annotations

import stat
import sys
from pathlib import Path

import pytest
from pytauri_next_cli.cli import CliError, _smoke

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell stub")


def _fake_app(root: Path, stdout: str, code: int) -> Path:
    """A `.app` whose executable prints `stdout` and exits with `code`."""
    app = root / "app1.app"
    macos = app / "Contents" / "MacOS"
    macos.mkdir(parents=True)
    exe = macos / "app1"
    exe.write_text(f"#!/bin/sh\ncat <<'EOF'\n{stdout}\nEOF\nexit {code}\n")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    driver = root / "drive.py"
    driver.write_text("")
    return app


def test_smoke_passes_when_all_checks_true(tmp_path: Path) -> None:
    app = _fake_app(tmp_path, '{"exit": 0, "startup_s": "1.2", "greet": true}', 0)
    _smoke([app], tmp_path / "drive.py", "app1")


def test_smoke_fails_on_false_check(tmp_path: Path) -> None:
    app = _fake_app(tmp_path, '{"greet": false}', 1)
    with pytest.raises(CliError, match="failed: \\['greet'\\]"):
        _smoke([app], tmp_path / "drive.py", "app1")


def test_smoke_fails_without_report(tmp_path: Path) -> None:
    app = _fake_app(tmp_path, "boom", 0)
    with pytest.raises(CliError, match="no report"):
        _smoke([app], tmp_path / "drive.py", "app1")


def test_smoke_fails_on_nonzero_exit_even_if_checks_pass(tmp_path: Path) -> None:
    app = _fake_app(tmp_path, '{"greet": true}', 3)
    with pytest.raises(CliError, match="exit 3"):
        _smoke([app], tmp_path / "drive.py", "app1")


def test_smoke_needs_an_app_bundle(tmp_path: Path) -> None:
    with pytest.raises(CliError, match="needs a macOS .app"):
        _smoke([tmp_path / "app1.dmg"], tmp_path / "drive.py", "app1")


def test_smoke_needs_driver_file(tmp_path: Path) -> None:
    app = _fake_app(tmp_path, '{"greet": true}', 0)
    with pytest.raises(CliError, match="driver not found"):
        _smoke([app], tmp_path / "missing.py", "app1")
