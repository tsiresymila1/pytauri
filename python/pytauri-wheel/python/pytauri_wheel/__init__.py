# DO NOT import any `pytauri` API here,
# Otherwise, in **user** code, if `pytauri` is imported first and then `pytauri_wheel`,
# it will cause a circular import issue:
# `user` -> `pytauri` -> `pytauri_wheel.ext_mod` -> `pytauri.__init__` -> `pytauri` -> `pytauri.__init__` -> ...

"""PyTauri precompiled wheels.

Due to the limitations of circular imports, we cannot import the `pytauri` module in `__init__.py`,
so the related APIs are placed in the [pytauri_wheel.lib][] module; the names below are
imported from it on first use: `from pytauri_wheel import Commands, run`.
"""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pytauri_wheel.lib import (
        AppHandle,
        Background,
        Channel,
        Commands,
        Emitter,
        InvokeException,
        JavaScriptChannelId,
        Listener,
        Manager,
        WebviewWindow,
        data_dir,
        run,
        sidecar_path,
    )

__all__ = [
    "AppHandle",
    "Background",
    "Channel",
    "Commands",
    "Emitter",
    "InvokeException",
    "JavaScriptChannelId",
    "Listener",
    "Manager",
    "WebviewWindow",
    "data_dir",
    "run",
    "sidecar_path",
]


def __getattr__(name: str) -> Any:
    """`from pytauri_wheel import Commands, run, ...`: imported on first use (see above)."""
    if name in __all__:
        from pytauri_wheel import lib  # noqa: PLC0415

        return getattr(lib, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
