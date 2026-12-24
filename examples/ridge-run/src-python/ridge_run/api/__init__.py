"""The pytauri commands, one module per domain. Importing them registers the commands."""

from ridge_run.api import photo, record, sound, track
from ridge_run.registry import commands

__all__ = ["commands", "photo", "record", "sound", "track"]
