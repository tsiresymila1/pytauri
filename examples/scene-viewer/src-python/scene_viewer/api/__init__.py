"""The pytauri commands, one module per domain. Importing them registers the commands."""

from scene_viewer.api import agent, board, building, export, project, scene
from scene_viewer.registry import commands

__all__ = ["agent", "board", "building", "commands", "export", "project", "scene"]
