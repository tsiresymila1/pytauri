"""The pytauri commands, one module per domain. Importing them registers the commands."""

from ridge_run.api import photo, record, track
from ridge_run.registry import commands

__all__ = ["commands", "photo", "record", "track"]
