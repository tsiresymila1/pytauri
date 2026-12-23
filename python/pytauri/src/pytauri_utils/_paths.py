"""Paths given by the frontend, kept inside a directory."""

from pathlib import Path, PureWindowsPath

__all__ = ["leaves_directory"]


def leaves_directory(path: str) -> bool:
    r"""Whether `path`, joined to a directory, could point outside of it.

    True for an absolute path, a root or a drive on any OS (`/x`, `C:x`, `\\server\x`:
    on Windows, `base / "/x"` is `C:\x`), and for `..`. The same rule on every OS,
    so an app behaves the same on all of them.
    """
    windows = PureWindowsPath(path)  # splits on `/` and `\`, knows drives
    return bool(Path(path).anchor or windows.anchor or ".." in windows.parts)
