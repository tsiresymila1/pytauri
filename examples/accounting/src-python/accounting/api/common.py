"""The command registry, and how a failure reaches the UI."""

from pathlib import Path

from pytauri_wheel import Commands, InvokeException

# the package directory holds app.toml and the capabilities (pytauri reads them from here)
commands = Commands(Path(__file__).resolve().parent.parent)


def fail(e: Exception) -> InvokeException:
    return InvokeException(str(e))
