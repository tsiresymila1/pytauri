"""`pytauri-next add/remove/info/icon`, like their `tauri` counterparts."""

from __future__ import annotations

import platform
import re
import shlex
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

from pytauri_next_cli.create import detect_manager

__all__ = ["PLUGINS", "ToolError", "add_plugin", "icon", "info", "remove_plugin"]

PLUGINS: dict[str, str | None] = {
    "autostart": "@tauri-apps/plugin-autostart",
    "clipboard-manager": "@tauri-apps/plugin-clipboard-manager",
    "deep-link": "@tauri-apps/plugin-deep-link",
    "dialog": "@tauri-apps/plugin-dialog",
    "fs": "@tauri-apps/plugin-fs",
    "global-shortcut": "@tauri-apps/plugin-global-shortcut",
    "http": "@tauri-apps/plugin-http",
    "notification": "@tauri-apps/plugin-notification",
    "opener": "@tauri-apps/plugin-opener",
    "os": "@tauri-apps/plugin-os",
    "persisted-scope": None,  # no JavaScript API
    "store": None,  # Python plugins: called through the generated TypeScript client
    "sql": None,
    "log": None,
    "keyring": None,
    "positioner": "@tauri-apps/plugin-positioner",
    "process": "@tauri-apps/plugin-process",
    "shell": "@tauri-apps/plugin-shell",
    "single-instance": None,  # launching again focuses the app: `second-instance` event
    "updater": "@tauri-apps/plugin-updater",
    "upload": "@tauri-apps/plugin-upload",
    "websocket": "@tauri-apps/plugin-websocket",
    "window-state": "@tauri-apps/plugin-window-state",
}
"""Built-in plugins of `pytauri-next-wheel` and their JavaScript package."""


class ToolError(Exception):
    """An error reported to the user without a traceback."""


def _log(msg: str) -> None:
    print(f"\033[36m[pytauri-next]\033[0m {msg}", file=sys.stderr, flush=True)


def _section(name: str) -> re.Pattern[str]:
    """A `[plugins.<name>]` table, up to the next table header."""
    return re.compile(
        rf"^\[plugins\.{re.escape(name)}\][^\n]*(?:\n|$)(?:(?!\[)[^\n]*(?:\n|$))*",
        re.MULTILINE,
    )


def _installed_python_plugins() -> list[str]:
    """Python plugins installed in this environment (`pytauri_next.plugins` entry points)."""
    from importlib.metadata import entry_points  # noqa: PLC0415

    return [ep.name for ep in entry_points(group="pytauri_next.plugins")]


def _check_plugin(name: str) -> None:
    if name not in PLUGINS and name not in _installed_python_plugins():
        raise ToolError(
            f"unknown plugin {name!r}: built-in {', '.join(PLUGINS)}; install a Python "
            "plugin first (e.g. `uv add pytauri-next-plugin-<name>`)"
        )


def _run_js(command: str, frontend_dir: Path) -> None:
    _log(f"running `{command}` in {frontend_dir}")
    if subprocess.run(shlex.split(command), cwd=frontend_dir, check=False).returncode:
        raise ToolError(f"`{command}` failed")


def _uses_pytauri_next(frontend_dir: Path) -> bool:
    """Whether the frontend depends on the `pytauri-next` npm package."""
    import json  # noqa: PLC0415

    try:
        data: dict[str, Any] = json.loads(
            (frontend_dir / "package.json").read_text("utf-8")
        )
    except (OSError, ValueError):
        return False
    return "pytauri-next" in {
        **data.get("dependencies", {}),
        **data.get("devDependencies", {}),
    }


def add_plugin(name: str, app_toml: Path, frontend_dir: Path) -> None:
    """Enable a built-in plugin in `app.toml` and install its JavaScript API."""
    _check_plugin(name)
    text = app_toml.read_text("utf-8")
    if _section(name).search(text):
        _log(f"[plugins.{name}] is already in {app_toml.name}")
    else:
        app_toml.write_text(text.rstrip("\n") + f"\n[plugins.{name}]\n", "utf-8")
        _log(f"added [plugins.{name}] to {app_toml}")
    package = PLUGINS.get(name)
    if package is None or not (frontend_dir / "package.json").is_file():
        return
    if _uses_pytauri_next(frontend_dir):
        # the `pytauri-next` npm package already ships every built-in plugin's API
        _log(f'use it with: import {{ ... }} from "pytauri-next/{name}"')
    else:
        _run_js(f"{detect_manager(frontend_dir).add} {package}", frontend_dir)


def remove_plugin(name: str, app_toml: Path, frontend_dir: Path) -> None:
    """Disable a built-in plugin in `app.toml` and uninstall its JavaScript API."""
    _check_plugin(name)
    text = app_toml.read_text("utf-8")
    new_text, count = _section(name).subn("", text)
    if count:
        app_toml.write_text(new_text, "utf-8")
        _log(f"removed [plugins.{name}] from {app_toml}")
    else:
        _log(f"[plugins.{name}] is not in {app_toml.name}")
    package = PLUGINS.get(name)
    if (
        package is not None
        and (frontend_dir / "package.json").is_file()
        and not _uses_pytauri_next(frontend_dir)
    ):
        _run_js(f"{detect_manager(frontend_dir).remove} {package}", frontend_dir)


def _version(command: list[str]) -> str:
    exe = shutil.which(command[0])
    if exe is None:
        return "not installed"
    try:
        out = subprocess.run(
            [exe, *command[1:]], capture_output=True, text=True, timeout=10, check=False
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return out.strip().splitlines()[0] if out.strip() else "unknown"


def _dist_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not installed"


def _webview() -> bool:
    """Whether the system web view the app windows need is installed."""
    if sys.platform == "linux":
        import ctypes.util  # noqa: PLC0415

        return ctypes.util.find_library("webkit2gtk-4.1") is not None
    if sys.platform == "win32":
        import winreg  # noqa: PLC0415

        key = r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                winreg.CloseKey(winreg.OpenKey(root, key))
                return True
            except OSError:
                pass
        return False
    return True  # macOS: WKWebView is part of the system


def _build_tools() -> list[str]:
    """What `dev`/`build` need on this OS: ✔ found, ✘ missing (with how to get it)."""
    # (found, name, what for, how to get it); "optional" in what: never an error
    checks: list[tuple[bool, str, str, str]] = [
        (
            shutil.which("uv") is not None,
            "uv",
            "everything",
            "https://docs.astral.sh/uv/",
        ),
        (
            shutil.which("node") is not None,
            "node",
            "the frontend",
            "https://nodejs.org",
        ),
    ]
    if sys.platform == "linux":
        checks += [
            (
                _webview(),
                "libwebkit2gtk-4.1",
                "app windows",
                "sudo apt install libwebkit2gtk-4.1-0 (Fedora: dnf install webkit2gtk4.1)",
            ),
            (
                shutil.which("rpmbuild") is not None,
                "rpmbuild",
                "the .rpm bundle (optional)",
                "sudo apt install rpm",
            ),
        ]
    elif sys.platform == "win32":
        checks += [
            (
                _webview(),
                "WebView2",
                "app windows (bundles install it)",
                "https://developer.microsoft.com/microsoft-edge/webview2/",
            ),
            (
                shutil.which("wix") is not None,
                "wix",
                "the .msi bundle (optional)",
                "dotnet tool install --global wix --version 6.0.2",
            ),
            (
                shutil.which("signtool") is not None,
                "signtool",
                "code signing (optional)",
                "Windows SDK",
            ),
        ]
    elif sys.platform == "darwin":
        checks += [
            (
                shutil.which("codesign") is not None,
                "codesign",
                "the .app",
                "xcode-select --install",
            ),
            (
                shutil.which("xcrun") is not None,
                "xcrun notarytool",
                "notarization (optional)",
                "xcode-select --install",
            ),
        ]
    ok = all(found or "optional" in what for found, _, what, _ in checks)
    lines = [f"[{'✔' if ok else '✘'}] Build tools"]
    for found, name, what, hint in checks:
        lines.append(f"    {'✔' if found else '✘'} {name}: {what}")
        if not found:
            lines.append(f"        -> {hint}")
    return lines


def info(app_config: dict[str, Any] | None, app_dir: Path | None) -> str:
    """Environment, packages and app summary, like `tauri info`."""
    lines = [
        "[✔] Environment",
        f"    - OS: {platform.system()} {platform.release()} {platform.machine()}",
        f"    - Python: {platform.python_version()} ({sys.executable})",
        f"    - uv: {_version(['uv', '--version'])}",
        f"    - node: {_version(['node', '--version'])}",
    ]
    lines += [
        f"    - {pm}: {_version([pm, '--version'])}"
        for pm in ("npm", "pnpm", "yarn", "bun")
    ]
    from pytauri_next_cli import android, ios  # noqa: PLC0415

    lines += ["", *_build_tools()]
    lines += ["", *android.report(), "", *ios.report()]
    lines += ["", "[-] Packages"]
    lines += [
        f"    - {dist}: {_dist_version(dist)}"
        for dist in ("pytauri-next", "pytauri-next-wheel", "pytauri-next-cli")
    ]
    if app_config is not None and app_dir is not None:
        build: dict[str, Any] = app_config.get("build", {})
        plugins = ", ".join(app_config.get("plugins", {})) or "none"
        lines += [
            "",
            "[-] App",
            f"    - productName: {app_config.get('productName', '?')}",
            f"    - version: {app_config.get('version', '?')}",
            f"    - identifier: {app_config.get('identifier', '?')}",
            f"    - config: {app_dir}",
            f"    - frontendDist: {build.get('frontendDist', '?')}",
            f"    - devUrl: {build.get('devUrl', '?')}",
            f"    - plugins: {plugins}",
        ]
    return "\n".join(lines)


_ICON_SIZES = {
    "32x32.png": 32,
    "128x128.png": 128,
    "128x128@2x.png": 256,
    "icon.png": 512,
}


def icon(source: Path, output: Path) -> list[Path]:
    """Generate the app icons from a square image (1024x1024 PNG recommended)."""
    try:
        from PIL import Image  # noqa: PLC0415
    except ImportError as e:
        raise ToolError("`icon` needs Pillow: pip install pillow") from e
    if not source.is_file():
        raise ToolError(f"{source} not found")
    image = Image.open(source).convert("RGBA")
    if image.width != image.height:
        raise ToolError(f"the icon must be square, got {image.width}x{image.height}")
    output.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for name, size in _ICON_SIZES.items():
        path = output / name
        image.resize((size, size), Image.Resampling.LANCZOS).save(path)  # pyright: ignore[reportUnknownMemberType]
        created.append(path)
    ico = output / "icon.ico"
    image.save(ico, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 256)])
    icns = output / "icon.icns"
    image.resize((1024, 1024), Image.Resampling.LANCZOS).save(icns)  # pyright: ignore[reportUnknownMemberType]
    return [*created, ico, icns]
