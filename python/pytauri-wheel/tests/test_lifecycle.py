"""Shutdown of a real app: exit codes, cleanup order, no hang, signals.

Needs a graphical session: `PYTAURI_DESKTOP_TESTS=1 uv run pytest tests/test_lifecycle.py`.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("PYTAURI_DESKTOP_TESTS") != "1",
    reason="set PYTAURI_DESKTOP_TESTS=1 (needs a graphical session)",
)

APP = Path(__file__).parent / "lifecycle_app" / "app.py"


def start(mode: str) -> subprocess.Popen[str]:
    env = {**os.environ, "MODE": mode}
    return subprocess.Popen(
        [sys.executable, str(APP)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def finish(proc: subprocess.Popen[str], timeout: float = 20) -> tuple[int, list[str]]:
    out, _ = proc.communicate(timeout=timeout)
    return proc.returncode, out.splitlines()


def test_exit_code_and_cleanup_order() -> None:
    code, lines = finish(start("exit"))
    assert code == 3
    order = [
        line for line in lines if line in ("ready", "task stopped", "lifespan closed")
    ]
    assert order == ["ready", "task stopped", "lifespan closed"]


def test_blocking_command_does_not_keep_the_app_alive() -> None:
    began = time.monotonic()
    code, lines = finish(start("blocking"))  # the command sleeps 30 s
    assert code == 3
    assert "lifespan closed" in lines
    assert time.monotonic() - began < 15


def test_task_ignoring_cancellation_is_abandoned() -> None:
    began = time.monotonic()
    code, lines = finish(start("stubborn"))
    assert code == 3
    assert "run returned 3" in lines
    assert time.monotonic() - began < 15


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGINT])
def test_signal_exits_cleanly(signum: int) -> None:
    proc = start("idle")
    assert proc.stdout is not None
    while proc.stdout.readline().strip() != "ready":
        pass
    proc.send_signal(signum)
    code, lines = finish(proc)
    assert code == 128 + signum
    assert "lifespan closed" in lines
