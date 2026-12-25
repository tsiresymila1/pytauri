"""In-process side of `pytauri-next dev`. Not a public API.

Started by the CLI as `python -m pytauri_next_cli._runner` with:

- `PYTAURI_NEXT_APP`: the entry point, `module:function`
- `PYTAURI_NEXT_DEV_URL`: the frontend dev server, used as `frontendDist`

It reads lists of changed `.py` files (one JSON array per line) on stdin and
hot reloads them: the modules are re-executed with `importlib.reload`, then
every `Commands` registry of a reloaded module gets the new handlers while
staying the same object. `Commands` looks handlers up at invoke time, so the
running app, its windows and the frontend state are kept.

The other module globals start again from the module's code. A module that holds
state (a connection, a cache) defines `__hot_reload__(previous)` to take it back:
it is called after the reload with the globals as they were before.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import threading
import traceback
from collections import UserDict
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType
from typing import Any, cast

__all__ = ["hot_reload"]


def _log(msg: str) -> None:
    print(f"\033[35m[pytauri-next]\033[0m {msg}", file=sys.stderr, flush=True)


def _modules_for(paths: Iterable[Path]) -> list[ModuleType]:
    wanted = {p.resolve() for p in paths}
    found: list[ModuleType] = []
    for mod in list(sys.modules.values()):
        file = getattr(mod, "__file__", None)
        if file and Path(file).resolve() in wanted:
            found.append(mod)
    return found


def _take_commands(
    mod: ModuleType, live_types: tuple[type[UserDict[Any, Any]], ...]
) -> list[tuple[UserDict[Any, Any], dict[Any, Any]]]:
    """Unregister the commands defined in `mod`, whose reload registers them again.

    A registry is often created in one module (`registry.py`) and filled by others
    (`api/track.py`): without this, `@commands.command()` refuses a name it already has.
    Returns the registries concerned, with their content before.
    """
    if not live_types:
        return []
    registries = {
        id(value): value
        for module in list(sys.modules.values())
        for value in list(getattr(module, "__dict__", {}).values())
        if isinstance(value, live_types)
    }
    taken: list[tuple[UserDict[Any, Any], dict[Any, Any]]] = []
    for registry in registries.values():
        content = dict(registry.data)
        own = [
            name
            for name, command in content.items()
            if getattr(getattr(command, "handler", None), "__module__", None)
            == mod.__name__
        ]
        if own:
            taken.append((registry, content))
        for name in own:
            del registry.data[name]
            # `Commands(experimental_gen_ts=True)`: the recorded types, for gen-ts
            recorded: dict[Any, Any] | None = getattr(
                registry, "_experimental_gen_ts", None
            )
            if recorded is not None:
                recorded.pop(name, None)
    return taken


def hot_reload(
    paths: Iterable[Path], live_types: tuple[type[UserDict[Any, Any]], ...]
) -> list[str]:
    """Reload the modules of `paths`, keeping instances of `live_types` alive.

    For each module attribute that was an instance of `live_types` before the
    reload, the old instance is refilled with the new instance's content and put
    back, so references held elsewhere (e.g. an invoke handler) see the new code.

    Returns the names of the reloaded modules. Raises if a module fails to reload;
    modules reloaded before the failure stay reloaded.
    """
    reloaded: list[str] = []
    for mod in _modules_for(paths):
        live: dict[str, UserDict[Any, Any]] = {
            k: v for k, v in vars(mod).items() if isinstance(v, live_types)
        }
        previous = dict(vars(mod))
        taken = _take_commands(mod, live_types)
        try:
            importlib.reload(mod)
        except BaseException:
            for registry, content in taken:  # the previous code goes on
                registry.data.clear()
                registry.data.update(content)
            raise
        for name, old in live.items():
            new: object = getattr(mod, name, None)
            if new is not old and isinstance(new, type(old)):
                old.data.clear()
                old.data.update(cast("UserDict[Any, Any]", new).data)
                # `Commands(experimental_gen_ts=True)`: the recorded types, for gen-ts
                recorded: object = getattr(
                    cast("object", new), "_experimental_gen_ts", None
                )
                if recorded is not None:
                    old.__dict__["_experimental_gen_ts"] = recorded
                setattr(mod, name, old)
        hook = vars(mod).get("__hot_reload__")
        if callable(hook):
            try:
                hook(previous)
            except Exception:
                traceback.print_exc()
                _log(f"`{mod.__name__}.__hot_reload__` failed: its state starts empty")
        reloaded.append(mod.__name__)
    return reloaded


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


def _watch_stdin() -> None:
    from pytauri.ipc import Commands  # noqa: PLC0415

    for line in sys.stdin:
        paths = [Path(p) for p in json.loads(line)]
        try:
            names = hot_reload(paths, (Commands,))
        except Exception:
            traceback.print_exc()
            _log("hot reload failed, still running the previous code")
            continue
        if names:
            _log("hot reloaded " + ", ".join(names))
            _regen_ts_client()
        else:
            _log("changed files are not imported by the app, nothing to reload")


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
    threading.Thread(target=_watch_stdin, daemon=True).start()
    # the app must run on the main thread (required by the macOS event loop)
    code = func()
    return code if isinstance(code, int) else 0


if __name__ == "__main__":
    sys.exit(main())
