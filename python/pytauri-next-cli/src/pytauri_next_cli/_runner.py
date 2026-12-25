"""In-process side of `pytauri-next dev`. Not a public API.

Started by the CLI as `python -m pytauri_next_cli._runner` with:

- `PYTAURI_NEXT_APP`: the entry point, `module:function`
- `PYTAURI_NEXT_DEV_URL`: the frontend dev server, used as `frontendDist`

It reads lists of changed `.py` files (one JSON array per line) on stdin, and hot reloads
them (see `_hot_reload`): the running app, its windows and the frontend state are kept.

The names of a module keep their value when their code did not change. A module can also do
it by hand, or close what was replaced, in `__hot_reload__(previous)`: it is called after the
reload with the globals as they were before.
"""

from __future__ import annotations

import importlib
import json
import os
import signal
import sys
import threading
import traceback
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pytauri_next_cli._hot_reload import Reloader
    from pytauri_next_cli._red_screen import RedScreen


def _log(msg: str) -> None:
    print(f"\033[35m[pytauri-next]\033[0m {msg}", file=sys.stderr, flush=True)


def _merge(target: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = dict(target)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)  # pyright: ignore[reportUnknownArgumentType]
        else:
            result[key] = value
    return result


def _patch_context_factory(dev_url: str | None, extra: dict[str, Any]) -> None:
    """Make `pytauri_wheel.lib.context_factory` merge `extra` and use `dev_url`.

    `extra` comes from `dev --config`; `dev_url` serves the frontend.
    """
    from pytauri_wheel import lib  # noqa: PLC0415

    original = lib.context_factory

    def context_factory(src_tauri_dir: Path, /, *, tauri_config: Any = None) -> Any:
        if isinstance(tauri_config, (str, bytes)):
            config: dict[str, Any] = json.loads(tauri_config)
        else:
            config = dict(tauri_config or {})
        config = _merge(config, extra)
        if dev_url is not None:
            config["build"] = {**config.get("build", {}), "frontendDist": dev_url}
        return original(src_tauri_dir, tauri_config=config)

    lib.context_factory = context_factory  # pyright: ignore[reportAttributeAccessIssue]


def _regen_ts_client() -> None:
    """After a hot reload: the TypeScript client of the new commands (`ts-client`)."""
    out_dir = os.environ.get("PYTAURI_NEXT_TS_CLIENT")
    if not out_dir:
        return
    from pytauri_next_cli._gents import generate  # noqa: PLC0415

    package = os.environ["PYTAURI_NEXT_APP"].partition(":")[0].split(".")[0]
    try:
        generate(
            package,
            out_dir,
            os.environ["PYTAURI_NEXT_JSON2TS"],
            os.environ.get("PYTAURI_NEXT_TS_MODULE", ""),
        )
    except Exception:
        traceback.print_exc()
        _log("could not update the TypeScript client")


_PREVIOUS = "The app goes on with the previous code. Fix it and save."


def _watch_stdin(reloader: Reloader, app: str, screen: RedScreen) -> None:
    for line in sys.stdin:
        message: Any = json.loads(line)
        if isinstance(message, dict):  # a file that `dev` did not send: it has an error
            screen.show("Error in the code", note=_PREVIOUS, **message)
            continue
        paths = [Path(p) for p in message]
        try:
            result = reloader.reload(paths)
        except SyntaxError as e:
            traceback.print_exception(type(e), e, None)
            _log("still running the previous code")
            screen.show_exception("Hot reload failed", e, _PREVIOUS)
            continue
        except Exception as e:
            traceback.print_exc()
            _log("hot reload failed, still running the previous code (r: restart)")
            screen.show_exception("Hot reload failed", e, _PREVIOUS)
            continue
        screen.clear()
        for warning in result.warnings:
            _log(f"warning: {warning}")
        if not result.modules:
            _log("nothing to reload: " + ", ".join(p.name for p in paths))
            continue
        _log("hot reloaded " + ", ".join(result.modules))
        restarted = _restart_background(result.replaced, result.removed)
        if restarted:
            _log("restarted the background tasks " + ", ".join(restarted))
        module, _, function = app.partition(":")
        main = getattr(sys.modules.get(module), function, None)
        if any(new is main for new in result.replaced.values()):
            _log(
                f"`{function}` already ran: press r to restart the app with the new one"
            )
        _regen_ts_client()
    # the pipe is closed: `dev` was killed, and cannot stop us
    os.kill(os.getpid(), signal.SIGTERM)


def _restart_background(replaced: dict[Any, Any], removed: list[Any]) -> list[str]:
    """`run(background=[...])`: start the new code of the tasks, instead of the old one."""
    from pytauri_wheel import lib  # noqa: PLC0415

    restart = getattr(lib, "restart_background", None)  # pytauri-next-wheel >= 0.9.18
    return [] if restart is None else restart(replaced, removed)


def _listen_for_debugger(port: int) -> None:
    """`dev --debug`: debugpy waits for an IDE to attach (breakpoints survive hot reloads)."""
    try:
        import debugpy  # pyright: ignore[reportMissingImports, reportMissingTypeStubs]  # noqa: PLC0415
    except ImportError:
        _log("`--debug` needs debugpy in the app's environment: uv add --dev debugpy")
        return
    debugpy.listen(("127.0.0.1", port))  # pyright: ignore[reportUnknownMemberType]
    _log(
        f"debugger listening on 127.0.0.1:{port}: attach your IDE (VS Code: F5, Attach)"
    )


def main() -> int:
    app = os.environ["PYTAURI_NEXT_APP"]
    dev_url: str | None = os.environ.get("PYTAURI_NEXT_DEV_URL") or None
    sys.path.insert(0, os.getcwd())
    # pick `pytauri-next-wheel` if several pytauri extension modules are installed;
    # must be set before anything imports `pytauri`
    os.environ.setdefault("_PYTAURI_DIST", "pytauri-next-wheel")

    debug_port = os.environ.get("PYTAURI_NEXT_DEBUG_PORT")
    if debug_port:
        _listen_for_debugger(int(debug_port))

    extra: dict[str, Any] = json.loads(os.environ.get("PYTAURI_NEXT_CONFIG") or "{}")
    if dev_url is not None or extra:
        _patch_context_factory(dev_url, extra)
    # `pytauri-next dev -- <args>`: the app sees them in `sys.argv`
    sys.argv = [app, *json.loads(os.environ.get("PYTAURI_NEXT_ARGS") or "[]")]

    module_name, _, func_name = app.partition(":")
    func = getattr(importlib.import_module(module_name), func_name)
    from pytauri.ipc import Commands  # noqa: PLC0415

    from pytauri_next_cli._hot_reload import Reloader  # noqa: PLC0415
    from pytauri_next_cli._red_screen import RedScreen  # noqa: PLC0415

    reloader = Reloader((Commands,))
    reloader.remember([module_name.partition(".")[0]])
    module = sys.modules[module_name.partition(".")[0]]
    screen = RedScreen(Path(str(module.__file__)).parent.parent)
    screen.start()
    threading.Thread(
        target=_watch_stdin, args=(reloader, app, screen), daemon=True
    ).start()
    # the app must run on the main thread (required by the macOS event loop)
    code = func()
    return code if isinstance(code, int) else 0


if __name__ == "__main__":
    sys.exit(main())
