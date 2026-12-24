"""Sounds: made by Python once, played by the page."""

from ridge_run.registry import commands
from ridge_run.services import engine


@commands.command()
def sound_engine() -> bytes:
    return engine.pack()
