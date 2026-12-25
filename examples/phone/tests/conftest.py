"""Fixtures of `pytauri_wheel.testing`: run the tests with `uv run pytauri-next test`."""

import pytest
from phone import commands as app_commands
from pytauri_wheel import Commands

pytest_plugins = ["pytauri_wheel.testing"]  # `app_handle` (a stand-in) and `e2e_run`


@pytest.fixture
def commands() -> Commands:
    """The app's commands, called without a window by `pytauri_wheel.testing.invoke`."""
    return app_commands
