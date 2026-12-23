"""Test helpers for pytauri apps: call commands without a window, and drive a bundled app.

Enable the fixtures in `conftest.py`:

    pytest_plugins = ["pytauri_wheel.testing"]

Then in a test:

    from pytauri_wheel.testing import invoke

    def test_greet(commands, app_handle):
        assert invoke(commands, "greet", {"name": "Ada"}, app_handle=app_handle) == "Hello, Ada!"

`commands` is your app's `pytauri.Commands` instance; provide it with a fixture in your `conftest.py`.
"""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any, Optional, Union
from unittest.mock import MagicMock

import anyio
import pytest

from pytauri_wheel.lib import AppHandle, Commands

__all__ = ["E2EReport", "app_handle", "e2e_run", "invoke", "run_bundled_app"]


def invoke(
    commands: Commands,
    name: str,
    body: Any = None,
    /,
    **states: Any,
) -> Any:
    """Call command `name` the way the frontend's `invoke(name, body)` does, without a window.

    `body` is JSON-encoded. `states` are the other parameters of the command, e.g. `app_handle=`.
    The reply is decoded from JSON when it is JSON, otherwise returned as is.
    A rejected command raises `InvokeException`, like in the app.
    """
    if name not in commands:
        raise KeyError(f"no command `{name}` registered")
    handler = commands[name].handler
    kwargs: dict[str, Any] = dict(states)
    if body is not None:
        kwargs["body"] = json.dumps(body).encode()

    async def _call() -> Any:
        return await handler(**kwargs)

    resp = anyio.run(_call)
    try:
        return json.loads(resp)
    except (TypeError, ValueError):  # not JSON: keep the raw reply
        return resp


@pytest.fixture
def app_handle() -> MagicMock:
    """A stand-in `AppHandle` for commands that take one; it does nothing."""
    return MagicMock(spec=AppHandle)


E2EReport = dict[str, Any]


def run_bundled_app(
    executable: Union[str, Path],
    driver: Union[str, Path],
    package: str,
    *,
    timeout: float = 120,
) -> E2EReport:
    """Run a bundled app with an e2e driver script and return its report.

    The driver runs inside the app (same contract as `.github/e2e/drive.py`): it drives the UI,
    prints one JSON object as its last stdout line, and exits 0 when all checks pass.
    The report gets a `returncode` key with the process exit code.
    """
    proc = subprocess.run(
        [str(executable), str(driver), package],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    report: E2EReport = {}
    if lines and lines[-1].lstrip().startswith("{"):
        report = json.loads(lines[-1])
    report["returncode"] = proc.returncode
    return report


@pytest.fixture
def e2e_run() -> Callable[..., E2EReport]:
    """Fixture: `run(package=..., executable=None, driver=None)` for a bundled app.

    Defaults come from the env vars `PYTAURI_E2E_APP` (executable) and `PYTAURI_E2E_DRIVER` (driver script).
    """

    def run(
        package: str,
        executable: Optional[Union[str, Path]] = None,
        driver: Optional[Union[str, Path]] = None,
        *,
        timeout: float = 120,
    ) -> E2EReport:
        exe = executable or os.environ.get("PYTAURI_E2E_APP")
        drv = driver or os.environ.get("PYTAURI_E2E_DRIVER")
        if not exe or not drv:
            pytest.skip(
                "set PYTAURI_E2E_APP and PYTAURI_E2E_DRIVER to run the e2e test"
            )
        return run_bundled_app(exe, drv, package, timeout=timeout)

    return run
