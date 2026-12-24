"""Fixtures of `pytauri_wheel.testing`: run the tests with `uv run pytauri-next test`."""

import pytest
from pytauri_wheel import Commands
from scene_viewer.api import commands as app_commands

pytest_plugins = ["pytauri_wheel.testing"]


@pytest.fixture
def commands() -> Commands:
    return app_commands
