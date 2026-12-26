"""The pytauri commands, one module per domain. Importing them registers the commands."""

from scene_viewer.api import (
    agent,
    board,
    building,
    chat,
    export,
    project,
    realistic,
    scene,
)
from scene_viewer.registry import commands

__all__ = [
    "agent",
    "board",
    "building",
    "chat",
    "commands",
    "export",
    "project",
    "realistic",
    "scene",
]
