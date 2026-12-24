"""Wiring: the commands and the window."""

from pytauri_wheel import run

from scene_viewer.api import commands


def main() -> int:
    """Run the app."""
    return run(commands)
