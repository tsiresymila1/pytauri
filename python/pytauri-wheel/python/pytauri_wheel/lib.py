"""PyTauri precompiled wheels.

# Usage

`pytauri-wheel` provides precompiled [pytauri.EXT_MOD][] for [pytauri][],
which means you can normally use the `pytauri` API, except for the following APIs provided by `pytauri-wheel`:

- [pytauri.builder_factory][] -> [pytauri_wheel.lib.builder_factory][]
- [pytauri.context_factory][] -> [pytauri_wheel.lib.context_factory][]
"""

import json
import sys
from collections.abc import Callable, Mapping
from inspect import signature
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional, Union, cast

from pytauri import Builder, Context
from pytauri import (
    builder_factory as pytauri_builder_factory,
)
from pytauri import (
    context_factory as pytauri_context_factory,
)
from pytauri.plugin import Plugin
from typing_extensions import TypeAliasType, TypeVar

if TYPE_CHECKING:
    from pytauri import Commands

if sys.version_info >= (3, 11):
    from tomllib import loads as _toml_loads
else:
    from tomli import (  # pyright: ignore[reportMissingImports]
        loads as _toml_loads,  # pyright: ignore[reportUnknownVariableType]
    )

_toml: Callable[[str], dict[str, Any]] = _toml_loads  # pyright: ignore[reportUnknownVariableType]

__all__ = [
    "APP_CONFIG",
    "PLUGIN_ENTRY_POINTS",
    "builder_factory",
    "context_factory",
    "load_app_config",
    "plugins",
]

APP_CONFIG = "app.toml"
"""The app config file, next to `capabilities/`: the config schema of
<https://schema.tauri.app/config/2>, where each `[plugins.<name>]` table also
enables that built-in plugin (see [pytauri_wheel.lib.plugins][])."""

_NO_DEFAULT_PERMISSION = frozenset({"persisted-scope"})
_CAPABILITY = "app-plugins"
"""Identifier of the capability granting `<plugin>:default` to the enabled plugins."""


_T = TypeVar("_T", infer_variance=True)

# TODO: move this to `pytauri.ffi._typing`
_PySerdeFrom = TypeAliasType("_PySerdeFrom", Union[str, bytes, _T], type_params=(_T,))
"""If `str` or `bytes` is provided, it will be JSON-deserialized into object `T`."""

# TODO: move this to `pytauri.ffi.lib`
_ConfigFrom = TypeAliasType("_ConfigFrom", Mapping[str, Any])
"""[tauri::Config](https://docs.rs/tauri/latest/tauri/struct.Config.html)"""


def builder_factory() -> Builder:
    """A factory function for creating a [pytauri.Builder][] instance.

    This is a type-hinted wrapper function for [pytauri.builder_factory][].
    """
    return pytauri_builder_factory()


def context_factory(
    src_tauri_dir: Path,
    /,
    *,
    tauri_config: Optional[_PySerdeFrom[_ConfigFrom]] = None,
) -> Context:
    """Generate a `Context` based on `tauri.conf.json`, `capabilities/` and etc in the `src_tauri_dir` directory.

    This type-hinted wrapper function for [pytauri.context_factory][].

    Args:
        src_tauri_dir: The **absolute** path of the pytauri project directory.
            In a typical Tauri project, it exists as the `src-tauri` directory;
            in the `pytauri-wheel` project, you only need to provide a similar file layout to `src-tauri`:
                ```text
                src-tauri/
                    __init__.py
                    tauri.conf.json
                    capabilities/
                    ...
                ```
        tauri_config: The config to be merged with `tauri.conf.json`, equivalent to the `--config` of `tauri-cli`.
            See: <https://tauri.app/develop/configuration-files/#extending-the-configuration>.

            If `str` or `bytes` is provided, it will be deserialized into a JSON object.

            ```python
            tauri_config = {
                "build": {
                    "frontendDist": "http://localhost:1420",
                },
            }

            # Or

            tauri_config = json.dumps(
                {
                    "build": {
                        "frontendDist": "http://localhost:1420",
                    },
                }
            )
            ```
    """
    if not src_tauri_dir.is_absolute():
        raise ValueError("`src_tauri_dir` must be an absolute path.")

    app_config = load_app_config(src_tauri_dir)
    if app_config is not None:
        config = _tauri_config(src_tauri_dir, app_config)
        if tauri_config is not None:
            override: Any = (
                json.loads(tauri_config)
                if isinstance(tauri_config, (str, bytes))
                else tauri_config
            )
            config = _merge(config, override)
        _check_frontend(src_tauri_dir, config)
        tauri_config = config
    return pytauri_context_factory(src_tauri_dir, tauri_config=tauri_config)


def _check_frontend(src_dir: Path, config: Mapping[str, Any]) -> None:
    """A clear error when the built frontend is missing (instead of "asset not found")."""
    dist = config.get("build", {}).get("frontendDist")
    if not isinstance(dist, str) or "://" in dist:
        return  # a dev server URL, or none
    directory = src_dir / dist
    if not (directory / "index.html").is_file():
        raise FileNotFoundError(
            f"the frontend is not built: {directory} has no index.html. "
            "Run the app with `pytauri-next dev`, or build it with `pytauri-next build`."
        )


def load_app_config(src_dir: Path, /) -> Optional[dict[str, Any]]:
    """`app.toml` in `src_dir`, or `None` without one."""
    path = src_dir / APP_CONFIG
    if not path.is_file():
        return None
    return _toml(path.read_text("utf-8"))


def _plugin_factories() -> dict[str, Callable[[], Plugin]]:
    from pytauri_plugins import (  # noqa: PLC0415
        autostart,
        clipboard_manager,
        deep_link,
        dialog,
        fs,
        global_shortcut,
        http,
        notification,
        opener,
        os,
        persisted_scope,
        positioner,
        process,
        shell,
        updater,
        upload,
        websocket,
        window_state,
    )

    return {
        "autostart": autostart.init,
        "clipboard-manager": clipboard_manager.init,
        "deep-link": deep_link.init,
        "dialog": dialog.init,
        "fs": fs.init,
        "global-shortcut": global_shortcut.Builder.build,
        "http": http.init,
        "notification": notification.init,
        "opener": opener.init,
        "os": os.init,
        "persisted-scope": persisted_scope.init,
        "positioner": positioner.init,
        "process": process.init,
        "shell": shell.init,
        "updater": updater.Builder.build,
        "upload": upload.init,
        "websocket": websocket.init,
        "window-state": window_state.Builder.build,
    }


PLUGIN_ENTRY_POINTS = "pytauri_next.plugins"
"""Entry point group of Python plugins: `name = "module:factory"`, where `factory(**config)`
returns a [pytauri_utils.plugin.Plugin][] (e.g. `store = "pytauri_utils.store:Store"`)."""


def _python_plugins() -> dict[str, Any]:
    from importlib.metadata import entry_points  # noqa: PLC0415

    return {ep.name: ep for ep in entry_points(group=PLUGIN_ENTRY_POINTS)}


def _enabled(app_config: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """The `[plugins.*]` of `app.toml`: (built-in plugins, Python plugins)."""
    names = list(app_config.get("plugins", {}))
    native = set(_plugin_factories())
    python = set(_python_plugins()) - native
    unknown = sorted(set(names) - native - python)
    if unknown:
        raise ValueError(
            f"{APP_CONFIG}: unknown plugins {unknown}; built-in: {sorted(native)}; "
            f"Python plugins installed: {sorted(python)} "
            "(single-instance needs a callback: initialize it in code)"
        )
    return [n for n in names if n in native], [n for n in names if n in python]


def plugins(src_dir: Path, commands: Optional["Commands"] = None, /) -> list[Plugin]:
    """The plugins enabled in `app.toml`, one `[plugins.<name>]` table each.

    ```toml
    [plugins.dialog]   # an empty table enables the plugin
    [plugins.fs]
    requireLiteralLeadingDot = false   # the plugin's own config
    [plugins.store]    # a Python plugin
    ```

    Built-in plugins are returned, for `builder.build(plugins=...)`; their
    `<name>:default` permissions are granted to every window (see
    [pytauri_wheel.lib.context_factory][]). Python plugins (packages declaring a
    `pytauri_next.plugins` entry point, like `store` and `sql`) are created with the
    table as keyword arguments and installed into `commands`: call this where
    `commands` is created, so that hot reload and `pytauri-next gen-ts` see them.
    """
    app_config = load_app_config(src_dir)
    if app_config is None:
        return []
    native, python = _enabled(app_config)
    if python:
        if commands is None:
            raise ValueError(
                f"{APP_CONFIG} enables the Python plugins {python}: "
                "pass your commands, `plugins(APP_DIR, commands)`"
            )
        entry_points = _python_plugins()
        for name in python:
            factory = entry_points[name].load()
            kwargs = dict(app_config["plugins"][name] or {})
            # plugins that need the app's identifier etc. take `app_config`
            if "app_config" in signature(factory).parameters:
                kwargs["app_config"] = app_config
            factory(**kwargs).install(commands)
    factories = _plugin_factories()
    return [factories[name]() for name in native]


def _capability_ids(src_dir: Path) -> list[str]:
    """Identifiers of the capability files in `src_dir/capabilities`."""
    ids: list[str] = []
    for path in sorted((src_dir / "capabilities").rglob("*")):
        if path.suffix == ".toml":
            data: Any = _toml(path.read_text("utf-8"))
        elif path.suffix == ".json":
            data = json.loads(path.read_text("utf-8"))
        else:
            continue
        caps = cast(
            "list[Any]",
            data if isinstance(data, list) else data.get("capabilities", [data]),
        )
        ids += [str(c["identifier"]) for c in caps if "identifier" in c]
    return ids


def _tauri_config(src_dir: Path, app_config: Mapping[str, Any]) -> dict[str, Any]:
    """`app_config` as a Tauri config, with a capability for the enabled plugins."""
    config = dict(app_config)
    enabled, _ = _enabled(app_config)
    # an empty table only enables the plugin: plugins without a config reject `{}`;
    # Python plugins are configured in Python
    config["plugins"] = {
        k: v for k, v in app_config.get("plugins", {}).items() if v and k in enabled
    }
    permissions = [f"{n}:default" for n in enabled if n not in _NO_DEFAULT_PERMISSION]
    if permissions:
        app = config["app"] = dict(config.get("app", {}))
        security = app["security"] = dict(app.get("security", {}))
        # listing capabilities in the config disables the files that are not listed
        listed = security.get("capabilities") or _capability_ids(src_dir)
        security["capabilities"] = [
            *listed,
            {"identifier": _CAPABILITY, "windows": ["*"], "permissions": permissions},
        ]
    return config


def _merge(target: Any, patch: Any) -> Any:
    """JSON merge patch (RFC 7386), like Tauri's `--config`."""
    if not isinstance(patch, Mapping):
        return patch
    result: dict[Any, Any] = (
        dict(cast("Mapping[Any, Any]", target)) if isinstance(target, Mapping) else {}
    )
    for key, value in cast("Mapping[Any, Any]", patch).items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = _merge(result.get(key), value)
    return result
