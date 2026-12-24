"""Photos: the page draws them, Python writes them in the Pictures folder."""

from pathlib import Path

from pytauri_wheel import AppHandle, InvokeException, Manager

from ridge_run.errors import GameError
from ridge_run.registry import commands
from ridge_run.services import photos


@commands.command()
def photo_save(body: bytes, app_handle: AppHandle) -> str:
    """Returns where the picture is."""
    directory = Path(Manager.path(app_handle).picture_dir()) / "Ridge Run"
    try:
        return str(photos.save(directory, body))
    except (GameError, OSError) as e:
        raise InvokeException(str(e)) from None
