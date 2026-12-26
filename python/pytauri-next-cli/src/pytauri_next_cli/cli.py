"""`pytauri-next` command line.

- `pytauri-next dev`: run the app against the frontend dev server, with
  hot reload of Python commands (cold restart on config changes).
- `pytauri-next build`: build the frontend, the Python sdist/wheel, then the bundles.

The app config (`app.toml`, shipped inside the Python package) is the single
source of truth for the app and its frontend (`build.devUrl`,
`build.beforeDevCommand`, `build.beforeBuildCommand`). Settings of the tooling
live in `pyproject.toml`:

```toml
[tool.pytauri-next]
app = "my_app:main"        # required: entry point, `module:function`
app-dir = "src/my_app"     # optional: directory of `app.toml`
frontend-dir = ".."        # optional: where frontend commands run
```

`Tauri.toml` / `tauri.conf.json` are still read in place of `app.toml`.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

from watchfiles import watch

from pytauri_next_cli import (
    _android_python,
    _dev,
    _ios_python,
    _lan,
    android,
    capabilities,
    ios,
    sidecar,
    update_check,
)
from pytauri_next_cli.android import AndroidError
from pytauri_next_cli.go import PACKAGE, GoPhone
from pytauri_next_cli.plugin import PluginError

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # pyright: ignore[reportMissingImports]


# typed alias: `tomli` is only installed (and typed) on Python < 3.11
_toml: Callable[[str], dict[str, Any]] = tomllib.loads  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]


__all__ = [
    "BUNDLES",
    "Project",
    "build",
    "bundle",
    "dev",
    "is_config_file",
    "load_project",
    "main",
]

CONFIG_NAMES = ("app.toml", "Tauri.toml", "tauri.conf.json")
_IGNORED_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "target",
        "__pycache__",
        "dist",
        "src-android",
        "src-ios",
    }
)


class CliError(Exception):
    """An error reported to the user without a traceback."""


@dataclass(frozen=True)
class Command:
    """A `beforeDevCommand` / `beforeBuildCommand` from the app config."""

    script: str
    cwd: Path
    wait: bool


@dataclass(frozen=True)
class Project:
    """Resolved settings of a pytauri-next project."""

    root: Path
    """Directory of `pyproject.toml`."""
    app: str
    """Entry point, `module:function`."""
    tauri_dir: Path
    frontend_dir: Path
    dev_url: str | None
    before_dev: Command | None
    before_build: Command | None
    python: str
    """Python version embedded by `bundle` (`[tool.pytauri-next] python`)."""
    frontend_dist: Path | None = None
    """Built frontend copied into the app's `frontend/` by `build`
    (`[tool.pytauri-next] frontend-dist`, set by `init`)."""
    ts_client: Path | None = None
    """Where `gen-ts` writes the TypeScript client (`[tool.pytauri-next] ts-client`)."""
    json2ts: str | None = None
    """Command converting JSON schemas to TypeScript (`[tool.pytauri-next] json2ts`)."""
    updater_url: str | None = None
    """Where the update payloads are hosted (`[tool.pytauri-next] updater-url`),
    used for the URLs of `latest.json`."""

    @property
    def target(self) -> Path:
        """Where `build` and `bundle` write: wheels in `wheels/`, bundles in `bundle/`."""
        return self.root / "target"


def _find_pyproject(start: Path) -> Path:
    for d in (start, *start.parents):
        p = d / "pyproject.toml"
        if p.is_file():
            data = _toml(p.read_text("utf-8"))
            if "pytauri-next" in data.get("tool", {}):
                return p
    raise CliError(
        "no pyproject.toml with a [tool.pytauri-next] section found "
        f"in {start} or its parents"
    )


def _find_tauri_dir(root: Path) -> Path:
    """The shallowest directory under `root` holding an app config."""
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _IGNORED_DIRS]
        if any(n in filenames for n in CONFIG_NAMES):
            found.append(Path(dirpath))
    if not found:
        raise CliError(
            f"no {' / '.join(CONFIG_NAMES)} found under {root}, "
            "set `app-dir` in [tool.pytauri-next]"
        )
    return min(found, key=lambda p: len(p.parts))


def _read_tauri_config(tauri_dir: Path) -> dict[str, Any]:
    for name in ("app.toml", "Tauri.toml"):
        toml_path = tauri_dir / name
        if toml_path.is_file():
            return _toml(toml_path.read_text("utf-8"))
    json_path = tauri_dir / "tauri.conf.json"
    if json_path.is_file():
        config: dict[str, Any] = json.loads(json_path.read_text("utf-8"))
        return config
    raise CliError(f"no {' / '.join(CONFIG_NAMES)} in {tauri_dir}")


def _parse_command(raw: object, frontend_dir: Path) -> Command | None:
    """Parse a `beforeDevCommand`: a string or `{script, cwd, wait}`."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, str):
        return Command(raw, frontend_dir, wait=False)
    if isinstance(raw, dict):
        script = raw.get("script")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if not isinstance(script, str):
            raise CliError("`script` of a before*Command must be a string")
        cwd = raw.get("cwd")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        return Command(
            script,
            frontend_dir / cwd if isinstance(cwd, str) else frontend_dir,
            wait=bool(raw.get("wait", False)),  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
        )
    raise CliError(f"invalid before*Command: {raw!r}")


def load_project(start: Path) -> Project:
    """Resolve the project from `start` (usually the current directory)."""
    pyproject = _find_pyproject(start.resolve())
    root = pyproject.parent
    tool: dict[str, Any] = _toml(pyproject.read_text("utf-8"))["tool"]["pytauri-next"]

    app = tool.get("app")
    if not isinstance(app, str) or ":" not in app:
        raise CliError('[tool.pytauri-next] `app` must be "module:function"')

    tauri_dir = (
        (root / tool.get("app-dir", tool.get("tauri-dir", ""))).resolve()
        if "app-dir" in tool or "tauri-dir" in tool
        else _find_tauri_dir(root)
    )
    if "frontend-dir" in tool:
        frontend_dir = (root / tool["frontend-dir"]).resolve()
    else:
        # the nearest ancestor with a `package.json`
        frontend_dir = next(
            (
                d
                for d in (tauri_dir, *tauri_dir.parents)
                if (d / "package.json").is_file()
            ),
            root,
        )

    build: dict[str, Any] = _read_tauri_config(tauri_dir).get("build", {})
    dev_url = build.get("devUrl")
    return Project(
        root=root,
        app=app,
        tauri_dir=tauri_dir,
        frontend_dir=frontend_dir,
        dev_url=dev_url if isinstance(dev_url, str) else None,
        before_dev=_parse_command(build.get("beforeDevCommand"), frontend_dir),
        before_build=_parse_command(build.get("beforeBuildCommand"), frontend_dir),
        frontend_dist=(
            (root / tool["frontend-dist"]).resolve()
            if "frontend-dist" in tool
            else None
        ),
        updater_url=os.environ.get("PYTAURI_NEXT_UPDATER_URL")
        or tool.get("updater-url"),
        ts_client=(root / tool["ts-client"]).resolve() if "ts-client" in tool else None,
        json2ts=tool.get("json2ts"),
        python=str(
            tool.get("python", f"{sys.version_info.major}.{sys.version_info.minor}")
        ),
    )


# ---------------------------------------------------------------------------
# processes


def _spawn(
    args: str | list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    **kw: Any,
) -> subprocess.Popen[Any]:
    # own process group, so that `pnpm dev` and its children can be stopped together
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    return subprocess.Popen(args, cwd=cwd, env=env, shell=isinstance(args, str), **kw)


def _stop(proc: subprocess.Popen[Any] | None, timeout: float = 5) -> None:
    if proc is None or proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    try:
        proc.wait(timeout)
    except subprocess.TimeoutExpired:
        if sys.platform != "win32":
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


def _wait_for_url(url: str, proc: subprocess.Popen[Any] | None, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while True:
        try:
            with urlopen(url, timeout=1):
                return
        except URLError as e:
            # an HTTP error status still means the server is up
            if getattr(e, "code", None) is not None:
                return
        except OSError:
            pass
        if proc is not None and proc.poll() is not None:
            raise CliError(f"beforeDevCommand exited with code {proc.returncode}")
        if time.monotonic() > deadline:
            raise CliError(f"timed out waiting for {url}")
        time.sleep(0.3)


def _log(msg: str) -> None:
    print(f"\033[36m[pytauri-next]\033[0m {msg}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# dev


def is_config_file(path: Path, tauri_dir: Path) -> bool:
    """Whether a change to `path` needs a cold restart (app config, capabilities)."""
    name = path.name
    if name == "app.toml" or (
        name.startswith(("Tauri.", "tauri."))
        and name.endswith((".toml", ".json", ".json5"))
    ):
        return True
    try:
        return path.relative_to(tauri_dir).parts[0] == "capabilities"
    except (ValueError, IndexError):
        return False


def _free_port(project: Project) -> Project:
    """The project, with another port for its dev server if its own is taken.

    Without this, the app would show the page of the other project that uses it.
    """
    port = urlsplit(project.dev_url or "").port
    if port is None or project.dev_url is None or project.before_dev is None:
        return project
    _free_dev_port(project.dev_url, project.before_dev.cwd)
    for _ in range(10):  # the one just stopped may take a moment
        if not _dev.port_in_use(port):
            return project
        time.sleep(0.1)
    moved = _dev.move_port(project.dev_url, project.before_dev.script, port)
    if moved is None:
        raise CliError(
            f"port {port} (`devUrl` in app.toml) is used by another program: stop it, or "
            "name another port in `devUrl` and `beforeDevCommand`"
        )
    url, script = moved
    _log(f"port {port} is used by another program: using {url}")
    return replace(
        project, dev_url=url, before_dev=replace(project.before_dev, script=script)
    )


def _start_frontend(project: Project) -> subprocess.Popen[Any] | None:
    """Run `beforeDevCommand`."""
    if project.before_dev is None:
        return None
    _log(f"running `{project.before_dev.script}` in {project.before_dev.cwd}")
    # a pipe that stays open, and closes with us, even killed: Vite then stops too. Not the
    # terminal, whose keys are ours
    return _spawn(
        project.before_dev.script, project.before_dev.cwd, stdin=subprocess.PIPE
    )


_DEPENDENCIES = ("pyproject.toml", "uv.lock")


def _sync(project: Project) -> None:
    """After `uv add` changed the project: wait for the end of the installation."""
    uv = shutil.which("uv")
    lock = project.root / "uv.lock"
    if uv and lock.is_file() and not os.environ.get("UV_NO_SYNC"):
        # it waits for the lock of the project, then has nothing left to do
        cmd = [uv, "sync", "--inexact", "--quiet"]
        subprocess.run(cmd, cwd=project.root, check=False)


def _broken(paths: Iterable[Path]) -> dict[str, str] | None:
    """The error of the first `.py`, `.toml` or `.json` that cannot be parsed; says it."""
    for path in paths:
        try:
            if path.suffix == ".py":
                compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
            elif path.suffix == ".toml":
                _toml(path.read_text("utf-8"))
            elif path.suffix == ".json":
                json.loads(path.read_text("utf-8"))
        except OSError:
            continue  # deleted
        except (SyntaxError, ValueError) as e:
            line = getattr(e, "lineno", None)
            where = f"{path}:{line}" if line else str(path)
            message = str(getattr(e, "msg", e))
            _log(f"{where}: {message}. The app goes on with the previous code")
            code = str(getattr(e, "text", None) or "").strip()
            return {
                "message": f"{type(e).__name__}: {message}",
                "where": f"{path.name}:{line}\n{code}" if line else path.name,
            }
    return None


def _runner_cmd(project: Project) -> list[str]:
    """The command running the app in dev: in a dev `.app` on macOS (see `_macos_dev_app`)."""
    if sys.platform == "darwin":
        app_exe = _macos_dev_app(project)
        if app_exe is not None:
            import sysconfig  # noqa: PLC0415

            # the copy of the interpreter is outside the venv: add its packages
            bootstrap = (
                "import runpy, site; "
                f"site.addsitedir({sysconfig.get_paths()['purelib']!r}); "
                "runpy.run_module('pytauri_next_cli._runner', run_name='__main__', alter_sys=True)"
            )
            return [str(app_exe), "-c", bootstrap]
    return [sys.executable, "-m", "pytauri_next_cli._runner"]


def _macos_dev_app(project: Project) -> Path | None:
    """A dev `<productName>.app`: macOS shows the app's name and icon in the Dock.

    Run as is, the venv's Python shows a generic icon and "Python 3.X"; it also has no
    bundle identifier (needed by notifications). The `.app` holds a copy of the
    interpreter (`Contents/lib` links to its standard library) and an `Info.plist`
    from `app.toml`. `None` when the interpreter is not a standalone build (then the
    app runs on the venv's Python as is).
    """
    import plistlib  # noqa: PLC0415

    from pytauri_next_cli.bundle import write_icns  # noqa: PLC0415

    base = Path(os.path.realpath(sys.executable))
    lib = base.parent.parent / "lib"
    import sysconfig  # noqa: PLC0415

    # the free-threaded build keeps its standard library in `lib/python3.14t`
    free_threaded = bool(sysconfig.get_config_var("Py_GIL_DISABLED"))
    pyver = f"python{sys.version_info.major}.{sys.version_info.minor}{'t' if free_threaded else ''}"
    if not (lib / pyver / "os.py").is_file():
        return None
    config = _read_tauri_config(project.tauri_dir)
    product = str(config.get("productName") or project.root.name)
    identifier = str(config.get("identifier", f"com.example.{product}"))
    # outside the project: frontend dev servers would watch the linked standard library
    contents = (
        Path.home()
        / "Library"
        / "Caches"
        / "pytauri-next"
        / "dev"
        / identifier
        / f"{product}.app"
        / "Contents"
    )
    exe = contents / "MacOS" / product
    (contents / "MacOS").mkdir(parents=True, exist_ok=True)
    if not exe.is_file() or exe.stat().st_size != base.stat().st_size:
        shutil.copy2(base, exe)
    link = contents / "lib"
    if not link.is_symlink() or os.readlink(link) != str(lib):
        link.unlink(missing_ok=True)
        link.symlink_to(lib)
    icons = [project.tauri_dir / i for i in config.get("bundle", {}).get("icon", [])]
    icns = contents / "Resources" / "icon.icns"
    newest = max((i.stat().st_mtime for i in icons if i.is_file()), default=0)
    if not icns.is_file() or icns.stat().st_mtime < newest:
        icns.parent.mkdir(exist_ok=True)
        write_icns(icons, icns)
    info = {
        "CFBundleExecutable": product,
        "CFBundleIdentifier": identifier,
        # the window is often behind the editor: macOS would slow it down
        "NSAppSleepDisabled": True,
        "CFBundleName": product,
        "CFBundleDisplayName": product,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": str(config.get("version", "0.1.0")),
        "NSHighResolutionCapable": True,
        **({"CFBundleIconFile": "icon.icns"} if icns.is_file() else {}),
    }
    with (contents / "Info.plist").open("wb") as f:
        plistlib.dump(info, f)
    return exe


def _free_dev_port(dev_url: str, cwd: Path) -> None:
    """Stop the dev server of this project that a killed `dev` left behind.

    Only a server that was started in `cwd`, and whose `dev` is gone: one of another project,
    or started by hand, is never touched.
    """
    port = urlsplit(dev_url).port
    if port is None or sys.platform == "win32" or shutil.which("lsof") is None:
        return

    def output(*cmd: str) -> str:
        return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout

    for found in output("lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN").split():
        directory = output("lsof", "-a", "-p", found, "-d", "cwd", "-Fn")
        if f"n{cwd.resolve()}" not in directory.splitlines():
            continue
        pid, group = found, ""  # npm runs sh, that runs vite: up to the first one
        while True:
            parent, _, command = (
                output("ps", "-o", "ppid=,command=", "-p", pid).strip().partition(" ")
            )
            if re.search(
                r"pytauri-next\S* ((android|ios) )?dev", command
            ) or not re.search(r"node|npm|yarn|bun|vite|\bsh\b", command):
                break  # a terminal, or `pytauri-next dev`: it is in use
            group = pid
            if parent == "1":
                _log(f"stopping the dev server left behind on port {port}")
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(os.getpgid(int(group)), signal.SIGTERM)
                break
            pid = parent


def dev(  # noqa: C901, PLR0912, PLR0915
    project: Project,
    *,
    cold: bool = False,
    watch_files: bool = True,
    wait_dev_server: bool = True,
    debug_port: int | None = None,
    config: dict[str, Any] | None = None,
    args: list[str] | None = None,
) -> int:
    """Run the app with the frontend dev server; hot reload `.py`, restart on config."""
    if project.before_dev is None or not project.before_dev.wait:
        project = _free_port(project)
    frontend = None
    runner: subprocess.Popen[str] | None = None

    def on_sigterm(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt  # run the cleanup below (closing the terminal, `kill`)

    signal.signal(signal.SIGTERM, on_sigterm)
    update_check.check_in_background(_log)
    try:
        if project.ts_client is not None and gen_ts(project) != 0:
            _log("warning: the TypeScript client was not generated")
        if project.before_dev is not None:
            frontend = _start_frontend(project)
            assert frontend is not None
            if project.before_dev.wait:
                if frontend.wait() != 0:
                    raise CliError("beforeDevCommand failed")
                frontend = None
        if project.dev_url is not None and wait_dev_server:
            _log(f"waiting for {project.dev_url}")
            _wait_for_url(project.dev_url, frontend, timeout=120)

        env = {
            **os.environ,
            "PYTAURI_NEXT_APP": project.app,
            "PYTAURI_NEXT_DEV_URL": project.dev_url or "",
            "PYTAURI_NEXT_CONFIG": json.dumps(config or {}),
            "PYTAURI_NEXT_ARGS": json.dumps(args or []),
            "PYTAURI_NEXT_TS_CLIENT": str(project.ts_client or ""),
            "PYTAURI_NEXT_JSON2TS": _json2ts(project) if project.ts_client else "",
            "PYTAURI_NEXT_TS_MODULE": _ts_api_module(project),
            "PYTHONUNBUFFERED": "1",
            # pytauri: failing commands reject with their traceback (browser console)
            "PYTAURI_NEXT_DEV": "1",
            "PYTAURI_NEXT_DEBUG_PORT": str(debug_port or ""),
        }

        def start() -> subprocess.Popen[str]:
            _log(f"starting {project.app}")
            cmd = _runner_cmd(project)
            try:  # next to the dev executable, like in a bundle (re-read: the config may change)
                bins = sidecar.external_bins(
                    _read_tauri_config(project.tauri_dir), project.tauri_dir
                )
            except sidecar.SidecarError as e:
                raise CliError(str(e)) from e
            sidecar.place(bins, Path(cmd[0]).parent, link=True)
            return _spawn(
                cmd,
                project.root,
                env,
                stdin=subprocess.PIPE,
                text=True,
            )

        runner = start()
        if not watch_files:
            return runner.wait()
        mode = "cold restart" if cold else "hot reload"
        _log(f"watching {project.root} ({mode} on .py, cold restart on app config)")
        _log(_dev.HELP)

        def interesting(_change: object, path: str) -> bool:
            p = Path(path)
            if _IGNORED_DIRS.intersection(p.parts):
                return False
            return (
                p.suffix == ".py"
                or is_config_file(p, project.tauri_dir)
                or (p.parent == project.root and p.name in _DEPENDENCIES)
            )

        def send(message: Any) -> None:
            if runner is not None and runner.stdin is not None:
                with contextlib.suppress(BrokenPipeError):
                    runner.stdin.write(json.dumps(message) + "\n")
                    runner.stdin.flush()

        waiting: set[Path] = set()  # changed, but not running yet: an error to fix
        with _dev.Keys().listen() as keys:
            for changes in watch(
                project.root,
                project.tauri_dir,
                watch_filter=interesting,
                yield_on_timeout=True,
                rust_timeout=300,
            ):
                key = keys.pop()
                if key == "q":
                    return 0
                if key == "h":
                    _log(_dev.HELP)
                if frontend is not None and frontend.poll() is not None:
                    _log(f"the dev server stopped (exit code {frontend.returncode})")
                    frontend = None
                if runner is not None:
                    code = runner.poll()
                    if code is not None:
                        if code == 0:  # the window was closed: the dev session ends
                            _log("app closed")
                            return 0
                        # a Python error: keep watching, the next saved file restarts the app
                        _log(
                            f"app crashed (exit code {code}): fix the error, save a file to restart"
                        )
                        runner = None
                waiting |= {Path(p) for _, p in changes}
                if key != "r":
                    if not changes:
                        continue
                    if error := _broken(waiting):
                        send(error)
                        continue
                paths, waiting = sorted(waiting), set()
                dependencies = [p for p in paths if p.name in _DEPENDENCIES]
                if (
                    key == "r"
                    or runner is None
                    or cold
                    or dependencies
                    or any(is_config_file(p, project.tauri_dir) for p in paths)
                ):
                    if dependencies:
                        _sync(project)
                    what = ", ".join(sorted({p.name for p in paths}))
                    _log(f"restarting: {what}" if what else "restarting")
                    _stop(runner)
                    if frontend is None and not (
                        project.before_dev is None or project.before_dev.wait
                    ):
                        frontend = _start_frontend(project)
                        if project.dev_url is not None:
                            _wait_for_url(project.dev_url, frontend, timeout=120)
                    runner = start()
                else:
                    send([str(p) for p in paths])
        return 0
    except KeyboardInterrupt:
        return 130
    finally:
        _stop(runner)
        _stop(frontend)


# ---------------------------------------------------------------------------
# build


def _json2ts(project: Project) -> str:
    """`[tool.pytauri-next] json2ts`, else the frontend's `json2ts` (absolute path)."""
    if project.json2ts:
        return project.json2ts
    bin_dir = project.frontend_dir / "node_modules" / ".bin"
    for name in ("json2ts.cmd", "json2ts") if sys.platform == "win32" else ("json2ts",):
        if (bin_dir / name).is_file():
            return f'"{bin_dir / name}"'
    return "npx --yes --package json-schema-to-typescript json2ts"


def _ts_api_module(project: Project) -> str:
    """`pytauri-next` when the frontend uses the npm package of that name, else ""."""
    package_json = project.frontend_dir / "package.json"
    try:
        data: dict[str, Any] = json.loads(package_json.read_text("utf-8"))
    except (OSError, ValueError):
        return ""
    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    return "pytauri-next" if "pytauri-next" in deps else ""


def _project_interpreter(root: Path) -> str:
    """The project's own Python (its `.venv`, where the app is installed), else this one."""
    for candidate in (
        root / ".venv" / "bin" / "python",
        root / ".venv" / "Scripts" / "python.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def gen_ts(project: Project) -> int:
    """Write the TypeScript client of the app's commands into `ts-client`."""
    if project.ts_client is None:
        raise CliError('set `ts-client` in [tool.pytauri-next], e.g. "src/client"')
    return subprocess.run(
        [
            _project_interpreter(project.root),
            "-m",
            "pytauri_next_cli._gents",
            project.app,
            str(project.ts_client),
            _json2ts(project),
            _ts_api_module(project),
        ],
        cwd=project.root,
        check=False,
    ).returncode


def build(project: Project) -> int:
    """Run `beforeBuildCommand`, then build the sdist and wheel into `target/wheels/`."""
    if project.ts_client is not None and gen_ts(project) != 0:
        raise CliError(
            "the code of the app has an error, see above: it cannot be imported"
        )
    if project.before_build is not None:
        _log(f"running `{project.before_build.script}` in {project.before_build.cwd}")
        code = subprocess.run(
            project.before_build.script,
            cwd=project.before_build.cwd,
            shell=True,
            check=False,
        ).returncode
        if code != 0:
            return code
    if project.frontend_dist is not None:
        if not project.frontend_dist.is_dir():
            raise CliError(f"no built frontend in {project.frontend_dist}")
        frontend = project.tauri_dir / "frontend"
        _log(f"copying {project.frontend_dist} -> {frontend}")
        shutil.rmtree(frontend, ignore_errors=True)
        shutil.copytree(project.frontend_dist, frontend)
    uv = shutil.which("uv")
    out_dir = project.target / "wheels"
    # `uv build` defaults to the uv workspace root `dist/`, keep it in the project
    args = [uv, "build", "-o"] if uv else [sys.executable, "-m", "build", "--outdir"]
    _log(f"building {project.root} -> {out_dir}")
    return subprocess.run(
        [*args, str(out_dir), str(project.root)], check=False
    ).returncode


PLATFORM_BUNDLES = {
    "darwin": ("app", "dmg"),
    "linux": ("deb", "appimage", "rpm"),
    "win32": ("app", "nsis", "msi"),
}
"""Bundles made on each OS (all by default), like tauri-cli's `--bundles`."""
BUNDLES: tuple[str, ...] = PLATFORM_BUNDLES.get(
    "linux" if sys.platform.startswith("linux") else sys.platform, ()
)


def _smoke(
    created: list[Path], driver: Path, package: str, timeout: float = 200
) -> None:
    """`--smoke`: run the bundled `.app` with an e2e driver; fail unless its checks pass.

    The driver follows `.github/e2e/drive.py`: last stdout line is a JSON object of
    checks (booleans) and extra info, exit 0 when all checks pass.
    """
    apps = [p for p in created if p.suffix == ".app"]
    if not apps:
        raise CliError("--smoke needs a macOS .app bundle (bundles 'app' or 'dmg')")
    if not driver.is_file():
        raise CliError(f"smoke driver not found: {driver}")
    exes = sorted(p for p in (apps[0] / "Contents" / "MacOS").iterdir() if p.is_file())
    _log(f"smoke: running {exes[0]} with {driver}")
    try:
        proc = subprocess.run(
            [str(exes[0]), str(driver), package],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as e:
        raise CliError(f"smoke: app did not finish within {timeout} s") from e
    report: dict[str, Any] = {}
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if lines and lines[-1].lstrip().startswith("{"):
        with contextlib.suppress(json.JSONDecodeError):
            report = json.loads(lines[-1])
    checks = {k: v for k, v in report.items() if isinstance(v, bool)}
    failed = sorted(k for k, v in checks.items() if not v)
    if proc.returncode != 0 or not checks or failed:
        raise CliError(
            f"smoke failed (exit {proc.returncode}, failed: {failed or 'no report'})\n"
            f"{proc.stderr[-2000:]}"
        )
    _log(f"smoke: ok, {len(checks)} checks")


def bundle(  # noqa: C901, PLR0912
    project: Project,
    *,
    bundles: list[str] | None = None,
    build_first: bool = True,
    smoke: Path | None = None,
) -> int:
    """Build the app (unless `build_first` is false), then standalone bundles.

    With `smoke`, the bundled app must pass that e2e driver before this returns 0.
    """
    from pytauri_next_cli import bundle as bundler  # noqa: PLC0415

    if not BUNDLES:
        raise CliError(f"no bundle can be made on {sys.platform}")
    if not bundles:
        bundles = list(BUNDLES)
        # optional by default: made when their tool is installed (rpmbuild, WiX)
        for name, tool in (("rpm", "rpmbuild"), ("msi", "wix")):
            if name in bundles and shutil.which(tool) is None:
                bundles.remove(name)
    unknown = sorted(set(bundles) - set(BUNDLES))
    if unknown:
        raise CliError(
            f"unknown bundles {unknown} on this OS, choose from {', '.join(BUNDLES)}"
        )
    if build_first:
        code = build(project)
        if code != 0:
            return code
    wheels = sorted(
        (project.target / "wheels").glob("*-py3-none-any.whl"),
        key=lambda p: p.stat().st_mtime,
    )
    if not wheels:
        raise CliError(
            f"no wheel in {project.target / 'wheels'}: run `pytauri-next build` first"
        )
    out_dir = project.target / "bundle"
    _log(
        f"bundling {wheels[-1].name} with Python {project.python}: {', '.join(bundles)}"
    )
    common: dict[str, Any] = {
        "entry": project.app,
        "wheel": wheels[-1],
        "tauri_config": _read_tauri_config(project.tauri_dir),
        "tauri_dir": project.tauri_dir,
        "python_version": project.python,
    }
    try:
        if sys.platform == "darwin":
            (out_dir / "macos").mkdir(parents=True, exist_ok=True)
            created = bundler.bundle_macos(
                **common, out_dir=out_dir / "macos", dmg="dmg" in bundles
            )
        elif sys.platform == "win32":
            created = bundler.bundle_windows(**common, out_dir=out_dir, bundles=bundles)
        else:
            created = bundler.bundle_linux(**common, out_dir=out_dir, bundles=bundles)
    except bundler.BundleError as e:
        raise CliError(str(e)) from e
    for path in created:
        _log(f"created {path}")
    if common["tauri_config"].get("bundle", {}).get("createUpdaterArtifacts"):
        _updater_artifacts(project, created, common["tauri_config"], out_dir)
    if smoke is not None:
        _smoke(created, smoke.resolve(), project.app.partition(":")[0])
    return 0


def changelog_notes(changelog: Path, version: str) -> str:
    """The section of `version` in a Keep a Changelog file (`## [1.2.0]`), or ""."""
    if not version or not changelog.is_file():
        return ""
    section: list[str] = []
    inside = False
    for line in changelog.read_text("utf-8").splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = (
                line[3:].strip().lstrip("[v").split("]")[0].split(" ")[0] == version
            )
        elif inside:
            section.append(line)
    return "\n".join(section).strip()


def _updater_artifacts(
    project: Project, created: list[Path], config: dict[str, Any], out_dir: Path
) -> None:
    """`bundle.createUpdaterArtifacts`: signed update payload and `latest.json`."""
    from pytauri_next_cli import bundle as bundler  # noqa: PLC0415
    from pytauri_next_cli.signer import (  # noqa: PLC0415
        SignerError,
        secret_key_from_env,
    )

    try:
        key = secret_key_from_env()
    except SignerError as e:
        raise CliError(f"PYTAURI_NEXT_SIGNING_PRIVATE_KEY: {e}") from e
    if key is None:
        raise CliError(
            "bundle.createUpdaterArtifacts needs PYTAURI_NEXT_SIGNING_PRIVATE_KEY "
            "(and _PASSWORD): create a key with `pytauri-next signer generate`"
        )
    if project.updater_url is None:
        _log(
            "warning: no `updater-url` in [tool.pytauri-next]: latest.json has bare "
            "file names, edit its URLs before publishing it"
        )
    try:
        files = bundler.updater_artifacts(
            created,
            tauri_config=config,
            out_dir=out_dir,
            key=key,
            base_url=project.updater_url,
            notes=os.environ.get("PYTAURI_NEXT_UPDATER_NOTES")
            or changelog_notes(
                project.root / "CHANGELOG.md", str(config.get("version", ""))
            ),
        )
    except bundler.BundleError as e:
        raise CliError(str(e)) from e
    for path in files:
        _log(f"created {path}")


# ---------------------------------------------------------------------------
# command line


def _config_arg(value: str) -> dict[str, Any]:
    """`--config`: a JSON string, or a `.json` / `.toml` file, merged into `app.toml`."""
    path = Path(value)
    try:
        if not value.lstrip().startswith("{") and path.is_file():
            text = path.read_text("utf-8")
            data: Any = _toml(text) if path.suffix == ".toml" else json.loads(text)
        else:
            data = json.loads(value)
    except (ValueError, OSError) as e:
        raise argparse.ArgumentTypeError(f"invalid config {value!r}: {e}") from e
    if not isinstance(data, dict):
        raise argparse.ArgumentTypeError(f"config must be an object, got {value!r}")
    return data  # pyright: ignore[reportUnknownVariableType]


def _merge(target: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = dict(target)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)  # pyright: ignore[reportUnknownArgumentType]
        else:
            result[key] = value
    return result


def _version() -> str:
    from importlib.metadata import version  # noqa: PLC0415

    return f"pytauri-next-cli {version('pytauri-next-cli')}"


def build_parser() -> argparse.ArgumentParser:  # noqa: PLR0915
    from pytauri_next_cli.create import MANAGERS, TEMPLATES  # noqa: PLC0415
    from pytauri_next_cli.tools import PLUGINS  # noqa: PLC0415

    parser = argparse.ArgumentParser(
        prog="pytauri-next",
        description="Build desktop apps with Python and a web frontend.",
    )
    parser.add_argument("-V", "--version", action="version", version=_version())
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    templates = [t for base in TEMPLATES for t in (base, f"{base}-ts")]
    p = sub.add_parser("new", help="create a new project (asks what is not given)")
    p.add_argument("name", nargs="?", help="project name, e.g. my-app")
    p.add_argument(
        "directory", nargs="?", type=Path, help="target directory (default: ./NAME)"
    )
    p.add_argument("-m", "--manager", choices=list(MANAGERS), help="package manager")
    p.add_argument(
        "-t",
        "--template",
        choices=templates,
        metavar="TEMPLATE",
        help=f"UI template: {', '.join(templates)}",
    )
    p.add_argument("--identifier", help="app identifier, e.g. com.example.my-app")
    p.add_argument(
        "--fastapi",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="add a FastAPI server inside the app (asked if not given)",
    )
    p.add_argument(
        "--mobile",
        action="store_true",
        help=argparse.SUPPRESS,  # accepted, for the older commands: every app runs on phones
    )
    p.add_argument("-y", "--yes", action="store_true", help="use defaults, do not ask")
    p.add_argument(
        "-f", "--force", action="store_true", help="overwrite the target directory"
    )

    p = sub.add_parser("init", help="add a Python app to an existing frontend project")
    p.add_argument("--app-name", "-A", help="app name, e.g. my-app")
    p.add_argument("--window-title", "-W", help="window title")
    p.add_argument(
        "--frontend-dist", "-D", help="built web assets, relative to the project"
    )
    p.add_argument("--dev-url", "-P", help="dev server URL")
    p.add_argument("--before-dev-command", help="frontend dev command")
    p.add_argument("--before-build-command", help="frontend build command")
    p.add_argument("--identifier", help="app identifier")
    p.add_argument("--ci", action="store_true", help="do not ask, use defaults")
    p.add_argument(
        "-f", "--force", action="store_true", help="overwrite pyproject.toml"
    )
    p.add_argument(
        "-d", "--directory", type=Path, default=Path(), help="project directory"
    )

    p = sub.add_parser(
        "dev", help="run the app with the frontend dev server and hot reload"
    )
    p.add_argument(
        "-c",
        "--config",
        type=_config_arg,
        action="append",
        default=[],
        help="JSON string or .json/.toml file merged into app.toml (repeatable)",
    )
    p.add_argument(
        "--cold", action="store_true", help="restart the app on every .py change"
    )
    p.add_argument(
        "--no-watch", action="store_true", help="do not watch files for changes"
    )
    p.add_argument(
        "--no-dev-server-wait",
        action="store_true",
        help="do not wait for the dev server to answer",
    )
    p.add_argument(
        "--debug",
        nargs="?",
        const=5678,
        type=int,
        metavar="PORT",
        help="let a debugger attach to the app (debugpy, default port 5678)",
    )
    p.add_argument("args", nargs="*", help="arguments for the app, after `--`")

    p = sub.add_parser("build", help="build the frontend, the wheel, then the bundles")
    p.add_argument(
        "-b",
        "--bundles",
        type=lambda v: v.split(","),
        default=None,
        help=f"bundles to make, comma separated: {', '.join(BUNDLES)}",
    )
    p.add_argument(
        "--no-bundle", action="store_true", help="only build the sdist and wheel"
    )
    p.add_argument(
        "--smoke",
        type=Path,
        default=None,
        metavar="DRIVER",
        help="run this e2e driver script on the bundled .app; fail if a check fails",
    )

    p = sub.add_parser("bundle", help="make standalone bundles of the built app")
    p.add_argument(
        "--smoke",
        type=Path,
        default=None,
        metavar="DRIVER",
        help="run this e2e driver script on the bundled .app; fail if a check fails",
    )
    p.add_argument(
        "-b",
        "--bundles",
        type=lambda v: v.split(","),
        default=None,
        help=f"bundles to make, comma separated: {', '.join(BUNDLES)}",
    )
    p.add_argument("--no-dmg", action="store_true", help=argparse.SUPPRESS)

    p = sub.add_parser(
        "add", help="enable a built-in plugin and install its JavaScript API"
    )
    p.add_argument(
        "plugin",
        metavar="PLUGIN",
        help=f"one of: {', '.join(PLUGINS)}",
    )
    p = sub.add_parser("remove", help="disable a built-in plugin")
    p.add_argument("plugin", metavar="PLUGIN")

    sub.add_parser("info", help="show the environment, packages and app config")

    sub.add_parser(
        "inspect", help="show the app config as Tauri resolves it, and its capabilities"
    )

    p = sub.add_parser(
        "capability",
        help="list and create capabilities (which windows get which permissions)",
    )
    cap_sub = p.add_subparsers(
        dest="capability_command", required=True, metavar="<command>"
    )
    cap_sub.add_parser("list", help="list the capabilities of the app")
    p2 = cap_sub.add_parser("new", help="create a capability file")
    p2.add_argument("identifier", metavar="IDENTIFIER")
    p2.add_argument(
        "--window",
        action="append",
        required=True,
        metavar="LABEL",
        help="window label the capability applies to (repeat for several)",
    )
    p2.add_argument(
        "--permission",
        action="append",
        default=[],
        metavar="PERMISSION",
        help="e.g. dialog:default (repeat for several)",
    )
    p2.add_argument("--description", default="", help="what the capability is for")
    p2.add_argument("--force", action="store_true", help="overwrite an existing file")

    p = sub.add_parser(
        "permission", help="grant or revoke a permission in a capability"
    )
    perm_sub = p.add_subparsers(
        dest="permission_command", required=True, metavar="<command>"
    )
    for name, help_text in (
        ("grant", "add a permission"),
        ("revoke", "remove a permission"),
    ):
        p2 = perm_sub.add_parser(name, help=help_text)
        p2.add_argument(
            "capability", metavar="CAPABILITY", help="capability identifier"
        )
        p2.add_argument("permission", metavar="PERMISSION", help="e.g. dialog:default")

    p = sub.add_parser("plugin", help="Python plugins: create one")
    plugin_sub = p.add_subparsers(
        dest="plugin_command", required=True, metavar="<command>"
    )
    p2 = plugin_sub.add_parser("new", help="create a Python plugin project")
    p2.add_argument("name", metavar="NAME", help="lowercase, e.g. my-tools")
    p2.add_argument(
        "--directory",
        type=Path,
        default=None,
        metavar="DIR",
        help="default: pytauri-NAME",
    )
    p2.add_argument(
        "--mobile",
        "--android",
        action="store_true",
        help="with a side in Kotlin and one in Swift: any API of Android and iOS",
    )
    p2.add_argument(
        "--force", action="store_true", help="write into a non-empty directory"
    )

    p = sub.add_parser("completions", help="print a shell completion script")
    p.add_argument("shell", choices=["bash", "zsh", "fish"])

    p = sub.add_parser(
        "test",
        help="run the app's pytest suite (commands via pytauri_wheel.testing)",
    )
    p.add_argument("pytest_args", nargs=argparse.REMAINDER, metavar="PYTEST_ARGS")

    p = sub.add_parser(
        "go",
        help="run on a phone that has PyTauri Go: scan the QR code (no SDK, no cable)",
    )
    p.add_argument(
        "--usb",
        action="store_true",
        help="through the cable of an Android phone, with adb, instead of the Wi-Fi",
    )
    p.add_argument(
        "--device",
        metavar="SERIAL",
        help="adb device, for --usb (default: the only one)",
    )
    p.add_argument(
        "--host",
        metavar="ADDRESS",
        help="address of this computer for the phone (default: the one on the network)",
    )
    p.add_argument(
        "--cold", action="store_true", help="restart the app on every Python change"
    )
    p.add_argument(
        "--wheels",
        type=Path,
        action="append",
        default=[],
        metavar="DIR",
        help="directory of Android wheels, besides PyPI and `index-urls`; repeatable",
    )
    p.set_defaults(rebuild=False)

    p = sub.add_parser(
        "android", help="Android: generate the Gradle project, build a signed app"
    )
    android_sub = p.add_subparsers(
        dest="android_command", required=True, metavar="<command>"
    )
    android_sub.add_parser(
        "init",
        help="generate the Android project (src-android/ for apps without Rust) "
        "and the release signing config",
    )

    def android_build_args(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--python-root",
            type=Path,
            metavar="DIR",
            help="Python root to embed (lib/python3.14), for apps with Rust; the others "
            "get the official CPython for Android and their dependencies",
        )
        p.add_argument(
            "--wheels",
            type=Path,
            action="append",
            default=[],
            metavar="DIR",
            help="directory of Android wheels, besides PyPI and `index-urls`; repeatable",
        )

    p = android_sub.add_parser(
        "build", help="stage the Python root, build the signed AAB (or APK)"
    )
    android_build_args(p)
    p.add_argument("--apk", action="store_true", help="build an APK instead of an AAB")
    p.add_argument(
        "--target",
        action="append",
        choices=sorted(android.ABIS),
        help="architecture (default: aarch64, the phones); repeatable",
    )
    p.add_argument(
        "--debug", action="store_true", help="a debug build (APK, faster to build)"
    )
    p = android_sub.add_parser(
        "dev",
        help="run on the device or emulator with the frontend dev server, and hot "
        "reload the frontend and Python without building the APK again",
    )
    android_build_args(p)
    p.add_argument(
        "--device", metavar="SERIAL", help="adb device (default: the only one)"
    )
    p.add_argument(
        "--cold", action="store_true", help="restart the app on every Python change"
    )
    p.add_argument(
        "--rebuild",
        action="store_true",
        help="build and install the APK even if it looks up to date",
    )
    p = android_sub.add_parser(
        "run",
        help="build a debug APK, install it on the device or emulator, start it and "
        "follow its logs",
    )
    android_build_args(p)
    p.add_argument(
        "--device", metavar="SERIAL", help="adb device (default: the only one)"
    )
    p.add_argument(
        "--release", action="store_true", help="a release build instead of a debug one"
    )
    p.add_argument(
        "--no-logs", action="store_true", help="return once started, without logcat"
    )

    p = android_sub.add_parser(
        "keystore", help="create the key that signs the releases of the app"
    )
    p.add_argument(
        "path",
        type=Path,
        nargs="?",
        help="default: ~/.pytauri-next/<app>.keystore (keep it, and out of git)",
    )
    p = android_sub.add_parser(
        "wheel", help="build the Android wheel of a package from its source"
    )
    p.add_argument("package", metavar="NAME==VERSION")
    p.add_argument("--target", choices=sorted(android.ABIS), default="aarch64")
    p.add_argument("--out", type=Path, help="default: the cache used by the builds")

    p = sub.add_parser(
        "ios", help="iOS: generate the Xcode project, build a signed app"
    )
    ios_sub = p.add_subparsers(dest="ios_command", required=True, metavar="<command>")
    ios_sub.add_parser("init", help="generate the Xcode project (src-ios/)")

    def ios_args(p: argparse.ArgumentParser, *, device: bool = True) -> None:
        p.add_argument(
            "--wheels",
            type=Path,
            action="append",
            default=[],
            metavar="DIR",
            help="directory of iOS wheels, besides PyPI and `index-urls`; repeatable",
        )
        if device:
            p.add_argument(
                "--device",
                metavar="NAME",
                help="name or UDID of a simulator, an iPhone or an iPad (default: the "
                "simulator that is open, else the best one)",
            )

    p = ios_sub.add_parser("build", help="build the signed .ipa, for the App Store")
    ios_args(p, device=False)
    p.add_argument(
        "--method",
        choices=("app-store-connect", "release-testing", "debugging"),
        default="app-store-connect",
        help="who can install it: the App Store and TestFlight (default), the devices "
        "registered in your team, or those of the developers",
    )
    p.add_argument(
        "--simulator",
        action="store_true",
        help="only a release .app for the simulators",
    )
    p = ios_sub.add_parser(
        "dev",
        help="run in the simulator or on an iPhone with the frontend dev server, and hot "
        "reload the frontend and Python without building the app again",
    )
    ios_args(p)
    p.add_argument(
        "--cold", action="store_true", help="restart the app on every Python change"
    )
    p.add_argument(
        "--rebuild",
        action="store_true",
        help="build and install the app even if it looks up to date",
    )
    p = ios_sub.add_parser(
        "run", help="build a debug app, install it, start it and follow its output"
    )
    ios_args(p)
    p.add_argument(
        "--release", action="store_true", help="a release build instead of a debug one"
    )
    p.add_argument(
        "--no-logs", action="store_true", help="return once started, without its output"
    )

    p = sub.add_parser("signer", help="update signing keys and signatures")
    signer_sub = p.add_subparsers(
        dest="signer_command", required=True, metavar="<command>"
    )
    p = signer_sub.add_parser("generate", help="create a key pair for signing updates")
    p.add_argument(
        "-w",
        "--write-keys",
        type=Path,
        help="secret key file (default: ~/.pytauri-next/<name>.key)",
    )
    p.add_argument(
        "-p", "--password", help="password of the secret key (asked if not given)"
    )
    p.add_argument("-f", "--force", action="store_true", help="overwrite existing keys")
    p.add_argument(
        "--ci", action="store_true", help="do not ask: empty password unless -p"
    )
    p = signer_sub.add_parser("sign", help="sign a file with your secret key")
    p.add_argument("file", type=Path)
    p.add_argument(
        "-k",
        "--private-key",
        help="secret key or its path (default: $PYTAURI_NEXT_SIGNING_PRIVATE_KEY)",
    )
    p.add_argument(
        "-p",
        "--password",
        help="password (default: $PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD)",
    )

    sub.add_parser(
        "gen-ts",
        help="generate the typed TypeScript client of the commands (ts-client)",
    )

    p = sub.add_parser("icon", help="generate the app icons from a square PNG")
    p.add_argument(
        "input",
        type=Path,
        nargs="?",
        default=Path("app-icon.png"),
        help="source image (default: ./app-icon.png)",
    )
    p.add_argument(
        "-o", "--output", type=Path, help="output directory (default: the app's icons/)"
    )
    return parser


def _signer(args: argparse.Namespace) -> int:
    import getpass  # noqa: PLC0415

    from pytauri_next_cli import signer  # noqa: PLC0415

    if args.signer_command == "generate":
        if args.write_keys is None:
            try:
                name = load_project(Path.cwd()).root.name
            except CliError:
                name = "app"
            key_path = Path.home() / ".pytauri-next" / f"{name}.key"
        else:
            key_path = args.write_keys
        pub_path = Path(f"{key_path}.pub")
        if key_path.exists() and not args.force:
            raise CliError(f"{key_path} already exists (use --force to replace it)")
        password = args.password
        if password is None:
            password = (
                ""
                if args.ci or not sys.stdin.isatty()
                else getpass.getpass("Password for the secret key (empty for none): ")
            )
        secret, public = signer.generate(password)
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_text(secret, "utf-8")
        key_path.chmod(0o600)
        pub_path.write_text(public, "utf-8")
        print(
            f"Secret key: {key_path}  (keep it private; losing it means no more updates)\n"
            f"Public key: {pub_path}\n\n"
            "In app.toml:\n\n"
            "[plugins.updater]\n"
            f'pubkey = "{public}"\n'
            'endpoints = ["https://example.com/latest.json"]\n\n'
            "[bundle]\ncreateUpdaterArtifacts = true\n\n"
            "When building:\n"
            f"  PYTAURI_NEXT_SIGNING_PRIVATE_KEY={key_path}\n"
            "  PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD=<password>"
        )
        return 0
    encoded = args.private_key or os.environ.get("PYTAURI_NEXT_SIGNING_PRIVATE_KEY")
    if not encoded:
        raise CliError("no secret key: pass -k or set PYTAURI_NEXT_SIGNING_PRIVATE_KEY")
    password = args.password
    if password is None:
        password = os.environ.get("PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD", "")
    try:
        key = signer.SecretKey.load(encoded, password)
    except signer.SignerError as e:
        raise CliError(str(e)) from e
    print(signer.sign_file(args.file, key))
    _log(f"created {args.file}.sig")
    return 0


def _next_steps(dest: Path, install: str) -> None:
    try:
        where = dest.relative_to(Path.cwd())
    except ValueError:
        where = dest
    print(
        "\nTemplate created! To get started run:\n"
        f"  cd {where}\n"
        f"  {install}\n"
        "  uv sync\n"
        "  uv run pytauri-next dev\n"
    )


def main(argv: list[str] | None = None) -> int:  # noqa: C901, PLR0912, PLR0915
    """Entry point of the `pytauri-next` command."""
    from pytauri_next_cli import create, tools  # noqa: PLC0415

    argv = sys.argv[1:] if argv is None else argv
    # `test`: everything after it goes to pytest, options included (`test -k greet -x`)
    if argv[:1] == ["test"]:
        args = build_parser().parse_args(["test"])
        args.pytest_args = argv[1:]
    else:
        args = build_parser().parse_args(argv)
    try:
        if args.command == "new":
            dest, manager = create.new(
                args.name,
                args.directory,
                manager=args.manager,
                template=args.template,
                identifier=args.identifier,
                fastapi=args.fastapi,
                yes=args.yes,
                force=args.force,
            )
            _next_steps(dest, manager.install)
            return 0
        if args.command == "init":
            app_dir = create.init(
                args.directory.resolve(),
                app_name=args.app_name,
                window_title=args.window_title,
                frontend_dist=args.frontend_dist,
                dev_url=args.dev_url,
                before_dev_command=args.before_dev_command,
                before_build_command=args.before_build_command,
                identifier=args.identifier,
                ci=args.ci,
                force=args.force,
            )
            _log(f"created {app_dir}, run `uv sync` then `uv run pytauri-next dev`")
            return 0
        if args.command == "signer":
            return _signer(args)
        if args.command == "completions":
            print(completion_script(build_parser(), args.shell), end="")
            return 0
        if args.command == "plugin":
            from pytauri_next_cli.plugin import new_plugin  # noqa: PLC0415

            dest = new_plugin(
                args.name, args.directory, mobile=args.mobile, force=args.force
            )
            _log(f"created {dest}; try: cd {dest} && uv run --extra test pytest")
            return 0
        if args.command == "info":
            try:
                project = load_project(Path.cwd())
                info_config, app_dir = (
                    _read_tauri_config(project.tauri_dir),
                    project.tauri_dir,
                )
            except CliError:
                info_config, app_dir = None, None
            print(tools.info(info_config, app_dir))
            return 0

        project = load_project(Path.cwd())
        if args.command == "inspect":
            print(inspect_text(project.tauri_dir))
            return 0
        if args.command == "capability":
            return _capability_command(project.tauri_dir, args)
        if args.command == "permission":
            return _permission_command(project.tauri_dir, args)
        if args.command == "dev":
            config: dict[str, Any] = {}
            for patch in args.config:
                config = _merge(config, patch)
            return dev(
                project,
                cold=args.cold,
                watch_files=not args.no_watch,
                wait_dev_server=not args.no_dev_server_wait,
                debug_port=args.debug,
                config=config,
                args=args.args,
            )
        if args.command == "build":
            if args.no_bundle:
                if args.smoke is not None:
                    raise CliError("--smoke needs bundles: drop --no-bundle")
                return build(project)
            return bundle(project, bundles=args.bundles, smoke=args.smoke)
        if args.command == "bundle":
            bundles = ["app"] if args.no_dmg else args.bundles
            return bundle(project, bundles=bundles, build_first=False, smoke=args.smoke)
        app_toml = project.tauri_dir / "app.toml"
        if args.command in ("add", "remove"):
            if not app_toml.is_file():
                raise CliError(f"no app.toml in {project.tauri_dir}")
            action = tools.add_plugin if args.command == "add" else tools.remove_plugin
            action(args.plugin, app_toml, project.frontend_dir)
            return 0
        if args.command == "gen-ts":
            return gen_ts(project)
        if args.command == "go":
            return _go(project, args)
        if args.command == "android":
            return _android_command(project, args)
        if args.command == "ios":
            return _ios_command(project, args)
        if args.command == "test":
            # `uv run` keeps the app's own environment; pytest is added for this run only
            pytest_cmd = [sys.executable, "-m", "pytest", *args.pytest_args]
            if shutil.which("uv"):
                pytest_cmd = [
                    "uv",
                    "run",
                    "--with",
                    "pytest",
                    "python",
                    "-m",
                    "pytest",
                    *args.pytest_args,
                ]
            return subprocess.call(pytest_cmd, cwd=project.root)
        if args.command == "icon":
            for path in tools.icon(
                args.input, args.output or project.tauri_dir / "icons"
            ):
                _log(f"created {path}")
            return 0
        raise AssertionError(args.command)
    except (
        CliError,
        create.CreateError,
        tools.ToolError,
        AndroidError,
        PluginError,
    ) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def inspect_text(tauri_dir: Path) -> str:
    """The app config the way Tauri reads it (`app.toml`), and the capabilities of the app."""
    config = _read_tauri_config(tauri_dir)
    app = config.get("app", {})
    lines = [
        f"product:    {config.get('productName', '?')} ({config.get('identifier', '?')})",
        "windows:    "
        + (
            ", ".join(str(w.get("title", "?")) for w in app.get("windows", []))
            or "none"
        ),
        "plugins:    " + (", ".join(sorted(config.get("plugins", {}))) or "none"),
    ]
    return "\n".join([*lines, *_capability_lines(tauri_dir)])


def _capability_lines(tauri_dir: Path) -> list[str]:
    caps = capabilities.list_capabilities(tauri_dir)
    if not caps:
        return ["capabilities: none"]
    return ["capabilities:"] + [
        f"  {cap.identifier}: windows {cap.windows}, permissions {cap.permissions}"
        for cap in caps
    ]


def _android_command(  # noqa: C901, PLR0912
    project: Project, args: argparse.Namespace
) -> int:
    """`android init|build|run|dev|keystore|wheel`.

    An app with Rust (`tauri.conf.json`) uses its own `src-tauri`; an app without
    (`app.toml`) gets the generated host `src-android/`.
    """
    command = args.android_command
    if command == "wheel":
        name, _, version = args.package.partition("==")
        if not version:
            raise CliError("give the version: NAME==VERSION")
        abi = android.ABIS[args.target]
        wheel = _android_python.build_wheel(
            name, version, abi, android.sdk_env(), args.out
        )
        _log(f"built {wheel}")
        return 0
    if command == "keystore":
        return _android_keystore(project, args.path)

    if not (project.tauri_dir / "app.toml").is_file():
        if command == "init":
            android.init(project.tauri_dir)
            _log("android: gen/android ready")
            return 0
        if command != "build" or args.python_root is None:
            raise CliError(
                "an app with Rust needs `android build --python-root DIR` "
                "(see scripts/android/build-python.sh)"
            )
        out = android.build(project.tauri_dir, args.python_root, aab=not args.apk)
        _log(f"built {out}")
        return 0

    src = android.find_pytauri_src()
    host = android.sync_host(project.root, project.tauri_dir)
    if android.set_icon(host, project.tauri_dir):
        _log("android: launcher icon updated")
    if command == "init":
        _log(f"android: {host.relative_to(project.root)}/ ready")
        return 0
    if command == "build":
        release = not args.debug
        saved = android.saved_key(project.app.partition(":")[0].split(".")[0])
        if release and saved and not os.environ.get("PYTAURI_ANDROID_KEYSTORE"):
            _log(f"signing with the key of {saved[0]}")
            os.environ.update(saved[1])
        targets = args.target or ["aarch64"]
        out = _android_build(
            project, args, src, targets, release=release, aab=release and not args.apk
        )
        if release and not (host / android.GENERATED / "keystore.properties").is_file():
            _log(
                "warning: not signed, it cannot be installed. Create a key with "
                "`pytauri-next android keystore`"
            )
        return 0

    package = android.application_id(android.app_config(project.tauri_dir))
    device = android.Device(package, args.device)
    if command == "dev":
        return _phone_dev(project, args, _AndroidDev(project, args, src, device))
    out = _android_build(
        project, args, src, [device.target()], release=args.release, aab=False
    )
    device.install(out)
    if not args.release:
        device.end_dev()
    logs = None if args.no_logs else _android_logs(device)
    device.restart()
    _log(f"started {device.package}")
    try:
        return 0 if logs is None else logs.wait()
    finally:
        _stop(logs)


def _android_keystore(project: Project, path: Path | None) -> int:
    name = project.app.partition(":")[0].split(".")[0]
    path = path or Path.home() / ".pytauri-next" / f"{name}.keystore"
    password = secrets.token_urlsafe(24)
    title = re.sub(r"[^\w .-]", "", project.root.name) or name
    android.make_key(path, "upload", password, f"CN={title}")
    env = path.with_suffix(".env")
    lines = {
        "PYTAURI_ANDROID_KEYSTORE": path.as_posix(),  # the shell drops a `\\`
        "PYTAURI_ANDROID_KEYSTORE_PASSWORD": password,
        "PYTAURI_ANDROID_KEY_ALIAS": "upload",
        "PYTAURI_ANDROID_KEY_PASSWORD": password,
    }
    env.touch(mode=0o600)
    text = "".join(f"{k}={shlex.quote(v)}\n" for k, v in lines.items())
    env.write_text(text, "utf-8")
    _log(f"created {path}, and {env} with its password: back them up, not in git")
    if path.parent == Path.home() / ".pytauri-next":
        _log("`pytauri-next android build` now signs the app with it")
    else:
        source = shlex.quote(env.as_posix())
        _log(f"to sign: set -a; . {source}; set +a; pytauri-next android build")
    return 0


def _android_build(
    project: Project,
    args: argparse.Namespace,
    src: Path | None,
    targets: list[str],
    *,
    release: bool,
    aab: bool,
) -> Path:
    """Build the app, its Python root for each target, and the APK or AAB."""
    env = android.sdk_env()
    if build(project) != 0:  # the frontend, then the app's wheel
        raise CliError("the app could not be built")
    app_wheels = sorted(
        (project.target / "wheels").glob("*.whl"), key=lambda p: p.stat().st_mtime
    )
    if not app_wheels:
        raise CliError(f"no wheel built in {project.target / 'wheels'}")
    roots = {}
    for target in targets:
        _log(f"installing {app_wheels[-1].name} and its dependencies for {target}")
        roots[target] = _android_python.build_root(
            [str(app_wheels[-1])],
            project.target / "android" / target,
            android.ABIS[target],
            env=env,
            config=_android_python.settings(project.root),
            release=release,
            wheels=[*args.wheels, android.CACHE / "wheels"],
            pytauri_src=src,
        )
    native = android.find_native(
        next(iter(roots.values())), android.app_config(project.tauri_dir)
    )
    if native:
        _log("Kotlin plugins: " + ", ".join(p.name for p in native))
    host = android.sync_host(
        project.root,
        project.tauri_dir,
        runtime=project.target / "android" / _android_python.RUNTIME,
        native=native,
    )
    out = android.build_host(
        host,
        project.app,
        roots,
        native,
        env=env,
        release=release,
        aab=aab,
        test_key=args.android_command == "run",
    )
    _log(f"built {out} ({out.stat().st_size / 1e6:.0f} MB)")
    return out


_LOGCAT_LINE = re.compile(r"^([A-Z])/([^(]+?)\s*\(\s*\d+\): ?(.*)$")


def _android_logs(
    device: android.Device, on_exit: Callable[[int], None] | None = None
) -> subprocess.Popen[Any]:
    """Print the app's logs from a thread; `on_exit(code)` when its Python side ends."""
    device.run("logcat", "-c", check=False)  # not the logs of the previous run
    # not in the terminal's process group: Ctrl+C must not cut the last logs
    proc = _spawn(
        device.logcat(),
        Path.cwd(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def follow() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            match = _LOGCAT_LINE.match(line.rstrip("\n"))
            if match is None:
                continue  # "--------- beginning of main"
            level, tag, message = match.groups()
            if tag == "Tauri/Console" and "Cannot redefine property: " in message:
                continue  # Tauri prepares the page twice: nothing is wrong
            if tag == "python":
                print(message, file=sys.stderr, flush=True)
            else:
                print(f"{level}/{tag}: {message}", file=sys.stderr, flush=True)
            ended = re.match(r"python exited with (-?\d+)", message)
            if tag == "pytauri" and ended and on_exit is not None:
                on_exit(int(ended.group(1)))

    threading.Thread(target=follow, daemon=True).start()
    return proc


def _package_dir(project: Project) -> Path:
    """The directory of the app's Python package, which `dev` on a phone copies."""
    package = project.app.partition(":")[0].split(".")[0]
    for d in (project.tauri_dir, *project.tauri_dir.parents):
        if d.name == package:
            return d
    raise CliError(f"app.toml must be inside the package `{package}` for `dev`")


def _android_ensure_apk(
    project: Project,
    args: argparse.Namespace,
    src: Path | None,
    device: android.Device,
    *,
    rebuild: bool = False,
) -> None:
    """Bring the debug APK of the device up to date, or only the packages next to it."""
    target = device.target()
    work = project.target / "android"
    stamp = work / f"dev-{device.serial}.json"
    config = _android_python.settings(project.root)
    requirements = _android_python.dependencies(project.root)

    def current() -> list[Any]:
        fingerprint = android.build_fingerprint(
            project.root, project.tauri_dir, args.wheels, src
        )
        return [fingerprint, device.installed_at()]

    installed = json.loads(stamp.read_text("utf-8")) if stamp.is_file() else None
    site = work / target / "lib" / "python3.14" / "site-packages"
    if (
        not rebuild
        and installed is not None
        and installed[:2] == current()
        and site.is_dir()
    ):
        if installed[2:] == [requirements]:
            _log("the installed APK is up to date")
            return
        _log("the dependencies changed: installing them for Android")
        added = _android_python.new_packages(
            requirements,
            site,
            work / "dev-site",
            android.ABIS[target],
            env=android.sdk_env(),
            index_urls=config.index_urls,
            wheels=[*args.wheels, android.CACHE / "wheels"],
            pytauri_src=src,
        )
        if added is not None:
            android.push_packages(device, work / "dev-site")
            _log("on the device: " + (", ".join(added) or "nothing new"))
            stamp.write_text(json.dumps([*installed[:2], requirements]), "utf-8")
            return
        _log("one of them needs another APK")
    out = _android_build(project, args, src, [target], release=False, aab=False)
    device.install(out)
    android.push_packages(device, None)
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(json.dumps([*current(), requirements]), "utf-8")


class _AndroidDev:
    """What `_phone_dev` needs of an Android device."""

    name = "android"
    artifact = "APK"
    suffix = ".kt"
    back = "plug it again"

    def __init__(
        self,
        project: Project,
        args: argparse.Namespace,
        src: Path | None,
        device: android.Device,
    ) -> None:
        self.device = device
        self.package = device.package
        self.label = device.serial
        self._build = (project, args, src, device)
        self._port = 0

    def ensure(self, *, rebuild: bool) -> None:
        """Bring what is installed up to date."""
        _android_ensure_apk(*self._build, rebuild=rebuild)

    def url(self, dev_url: str) -> str:
        """The dev server, seen from the device: `start` forwards its port."""
        self._port = urlsplit(dev_url).port or 0
        return dev_url

    def start(
        self,
        package_dir: Path,
        env: dict[str, str],
        logs: subprocess.Popen[Any] | None,
        on_exit: Callable[[int], None],
    ) -> subprocess.Popen[Any]:
        """Send the code of the app, and start it again."""
        # forgotten by a device that was unplugged
        self.device.run("reverse", f"tcp:{self._port}", f"tcp:{self._port}")
        self.device.stop()
        android.push_dev(self.device, package_dir, env)
        if logs is None or logs.poll() is not None:
            logs = _android_logs(self.device, on_exit)
        self.device.restart()
        return logs

    def follow(
        self, _logs: subprocess.Popen[Any], on_exit: Callable[[int], None]
    ) -> subprocess.Popen[Any]:
        """The logs ended, but not the device: adb was restarted."""
        return _android_logs(self.device, on_exit)

    def running(self, _logs: subprocess.Popen[Any] | None) -> bool:
        return self.device.running()

    def connected(self) -> bool:
        return self.device.connected()

    def push(self, package_dir: Path, paths: list[Path]) -> None:
        """Send the changed files, for the app to reload them."""
        android.push_changes(self.device, package_dir, paths)

    def message(self, error: Any) -> None:
        """Show an error on the screen of the app."""
        android.push_message(self.device, error)

    def end(self) -> None:
        self.device.stop()
        self.device.end_dev()
        self.device.run("reverse", "--remove", f"tcp:{self._port}", check=False)


class _IosDev:
    """What `_phone_dev` needs of a simulator, or of an iPhone."""

    name = "ios"
    artifact = "app"
    suffix = ".swift"
    back = "open it again"

    def __init__(
        self,
        project: Project,
        args: argparse.Namespace,
        src: Path | None,
        device: ios.Simulator | ios.Iphone,
    ) -> None:
        self.device = device
        self.package = ios.bundle_id(android.app_config(project.tauri_dir))
        self.label = device.label
        self._build = (project, args, src, device)

    def ensure(self, *, rebuild: bool) -> None:
        """Bring what is installed up to date."""
        _ios_ensure_app(*self._build, rebuild=rebuild)

    def url(self, dev_url: str) -> str:
        """The dev server, seen from the device."""
        if self.device.slice.simulator:
            return dev_url  # it shares the network of the Mac
        return _lan.share_url(dev_url)

    def start(
        self,
        package_dir: Path,
        env: dict[str, str],
        logs: subprocess.Popen[Any] | None,
        on_exit: Callable[[int], None],
    ) -> subprocess.Popen[Any]:
        """Send the code of the app, and start it again."""
        if logs is not None:
            logs.poll() is None and setattr(logs, "replaced", True)
            self.device.stop(self.package)
        files = android.dev_files(package_dir, env)
        self.device.push(self.package, "dev", files, clean=True)
        return _ios_logs(self.device, self.package, on_exit)

    def follow(
        self, logs: subprocess.Popen[Any], _on_exit: Callable[[int], None]
    ) -> subprocess.Popen[Any]:
        """They end with the app: `on_exit` said it."""
        return logs

    def running(self, logs: subprocess.Popen[Any] | None) -> bool:
        return logs is not None and logs.poll() is None

    def connected(self) -> bool:
        return self.device.connected()

    def push(self, package_dir: Path, paths: list[Path]) -> None:
        """Send the changed files, for the app to reload them."""

        def name(path: Path) -> str:
            return path.relative_to(package_dir.parent).as_posix()

        gone = [f"dev/{name(p)}" for p in paths if not p.exists()]
        if gone:
            self.device.remove(self.package, gone)
        files = {name(p): p.read_bytes() for p in paths if p.is_file()}
        self.device.push(self.package, "dev", files, clean=False)
        if modules := [n for n in files if n.endswith(".py")]:
            self.message(modules)

    def message(self, error: Any) -> None:
        """Modules to reload, or an error to show on the screen of the app."""
        self.device.append(self.package, "dev/changes", json.dumps(error) + "\n")

    def end(self) -> None:
        self.device.stop(self.package)
        self.device.remove(self.package, ["dev"])


def _ios_command(project: Project, args: argparse.Namespace) -> int:  # noqa: C901
    """`ios init|build|run|dev`, for an app without Rust (`app.toml`)."""
    if not (project.tauri_dir / "app.toml").is_file():
        raise CliError("`ios` is for the apps without Rust: with app.toml")
    ios.check_xcode()
    src = android.find_pytauri_src()
    host = ios.sync_host(project.root, project.tauri_dir)
    if ios.set_icon(host, project.tauri_dir):
        _log("ios: icon updated")
    command = args.ios_command
    if command == "init":
        _log(f"ios: {host.relative_to(project.root)}/ ready")
        return 0
    work = project.target / "ios"
    if command == "build":
        target = _ios_python.SLICES["simulator" if args.simulator else "device"]
        if not args.simulator:
            ios.need_team(_ios_python.settings(project.root))
        host = _ios_prepare(project, args, src, target, release=True)
        if args.simulator:
            out = ios.build_app(host, target, work, release=True)
        else:
            out = ios.build_ipa(host, work, args.method)
        _log(f"built {out}")
        return 0

    device = ios.find_device(args.device)
    _log(f"device: {device.label}")
    if not device.slice.simulator:
        ios.need_team(_ios_python.settings(project.root))
    device.open()
    if command == "dev":
        return _phone_dev(project, args, _IosDev(project, args, src, device))
    package = ios.bundle_id(android.app_config(project.tauri_dir))
    host = _ios_prepare(project, args, src, device.slice, release=args.release)
    out = ios.build_app(host, device.slice, work, release=args.release)
    _log(f"built {out}")
    device.install(out)
    if not args.release:
        device.remove(package, ["dev", "dev-site"])
    if args.no_logs:
        device.start(package)
        _log(f"started {package}")
        return 0
    logs = _ios_logs(device, package)
    _log(f"started {package}")
    try:
        return logs.wait()
    finally:
        _stop(logs)


def _ios_prepare(
    project: Project,
    args: argparse.Namespace,
    src: Path | None,
    target: _ios_python.Slice,
    *,
    release: bool,
) -> Path:
    """Build the frontend, the wheel of the app, and its Python; returns `src-ios`."""
    if build(project) != 0:
        raise CliError("the app could not be built")
    app_wheels = sorted(
        (project.target / "wheels").glob("*.whl"), key=lambda p: p.stat().st_mtime
    )
    if not app_wheels:
        raise CliError(f"no wheel built in {project.target / 'wheels'}")
    config = android.app_config(project.tauri_dir)
    _log(f"installing {app_wheels[-1].name} and its dependencies for {target.name}")
    root = _ios_python.build_root(
        [str(app_wheels[-1])],
        project.target / "ios" / target.name,
        target,
        bundle=ios.bundle_id(config),
        env=dict(os.environ),
        config=_ios_python.settings(project.root),
        release=release,
        wheels=[*args.wheels, _ios_python.CACHE / "wheels"],
        pytauri_src=src,
    )
    ios.write_config(root, project.app, release=release)
    plugins = ios.find_native(root / "python", config)
    if plugins:
        _log("Swift plugins: " + ", ".join(p.name for p in plugins))
    return ios.sync_host(
        project.root,
        project.tauri_dir,
        out=project.target / "ios",
        plugins=plugins,
        runtime=root / _ios_python.RUNTIME,
    )


def _ios_ensure_app(
    project: Project,
    args: argparse.Namespace,
    src: Path | None,
    device: ios.Simulator | ios.Iphone,
    *,
    rebuild: bool = False,
) -> None:
    """Bring the debug app of the device up to date, or only the packages next to it."""
    work = project.target / "ios"
    stamp = work / f"dev-{device.udid}.json"
    config = _ios_python.settings(project.root)
    requirements = _android_python.dependencies(project.root)
    package = ios.bundle_id(android.app_config(project.tauri_dir))

    def current() -> list[Any]:
        fingerprint = ios.build_fingerprint(
            project.root, project.tauri_dir, args.wheels, src
        )
        return [fingerprint, device.installed(package)]

    installed = json.loads(stamp.read_text("utf-8")) if stamp.is_file() else None
    site = work / device.slice.name / "python/lib/python3.14/site-packages"
    if (
        not rebuild
        and installed is not None
        and installed[:2] == current()
        and site.is_dir()
    ):
        if installed[2:] == [requirements]:
            _log("the installed app is up to date")
            return
        _log("the dependencies changed: installing them for iOS")
        added = _android_python.new_packages(
            requirements,
            site,
            work / "dev-site",
            device.slice,
            env=dict(os.environ),
            index_urls=config.index_urls,
            wheels=[*args.wheels, _ios_python.CACHE / "wheels"],
            pytauri_src=src,
        )
        if added is not None:
            files = {
                p.relative_to(work / "dev-site").as_posix(): p.read_bytes()
                for p in (work / "dev-site").rglob("*")
                if p.is_file()
            }
            device.push(package, "dev-site", files, clean=True)
            _log("on the device: " + (", ".join(added) or "nothing new"))
            stamp.write_text(json.dumps([*installed[:2], requirements]), "utf-8")
            return
        _log("one of them needs another build")
    host = _ios_prepare(project, args, src, device.slice, release=False)
    out = ios.build_app(host, device.slice, work, release=False)
    device.install(out)
    device.push(package, "dev-site", {}, clean=True)
    stamp.write_text(json.dumps([*current(), requirements]), "utf-8")


def _ios_logs(
    device: ios.Simulator | ios.Iphone,
    package: str,
    on_exit: Callable[[int], None] | None = None,
) -> subprocess.Popen[Any]:
    """Start the app, and print what it writes from a thread; `on_exit` when it ends."""
    proc = _spawn(
        device.launch(package),
        Path.cwd(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def follow() -> None:
        assert proc.stdout is not None
        crashed = False
        for line in proc.stdout:
            text = line.rstrip()
            if text.startswith(f"{package}: "):
                continue  # its process, from simctl
            # the native side stays to show the error on the screen
            if text.startswith("[pytauri] failed: "):
                crashed = True
                if on_exit is not None:
                    on_exit(1)
            print(text, file=sys.stderr, flush=True)
        proc.wait()
        if on_exit is not None and not crashed and not getattr(proc, "replaced", False):
            on_exit(0)

    threading.Thread(target=follow, daemon=True).start()
    return proc


def _go(project: Project, args: argparse.Namespace) -> int:
    """`go`: on the phones that scan the QR code."""
    if not (project.tauri_dir / "app.toml").is_file():
        raise CliError("`go` is for the apps without Rust: with app.toml")
    device = None
    if args.usb or args.device:
        device = android.Device(PACKAGE, args.device or android.usb_device())
    return _phone_dev(
        project,
        args,
        GoPhone(
            project.root,
            project.tauri_dir,
            wheels=args.wheels,
            log=_log,
            host=args.host,
            device=device,
        ),
    )


def _phone_dev(  # noqa: C901, PLR0912, PLR0915
    project: Project, args: argparse.Namespace, phone: _AndroidDev | _IosDev | GoPhone
) -> int:
    """`android dev`, `ios dev`, `go`: hot reload on the device, without building the app again.

    The page comes from the dev server of this computer, the Python code from a private
    directory of the app, where the sources are copied at each change.
    """
    if project.dev_url is None:
        raise CliError(f"`{phone.name} dev` needs `build.devUrl` in app.toml")
    if urlsplit(project.dev_url).port is None:
        raise CliError(f"no port in devUrl {project.dev_url}")
    package_dir = _package_dir(project)
    phone.ensure(rebuild=args.rebuild)
    project = _free_port(project)
    dev_url = project.dev_url
    assert dev_url is not None
    frontend = logs = None
    ended = threading.Event()  # the app's Python side is over

    def on_exit(code: int) -> None:
        ended.set()
        what = "app closed" if code == 0 else f"app crashed (exit code {code})"
        _log(f"{what}: save a file or press r to start it again, q to stop")

    def on_sigterm(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt  # run the cleanup below

    env = {
        "PYTAURI_NEXT_APP": project.app,
        "PYTAURI_NEXT_DEV_URL": phone.url(dev_url),
        "PYTAURI_NEXT_DEV": "1",
    }

    def start() -> None:
        nonlocal logs, frontend
        if project.before_dev is not None and (
            frontend is None or frontend.poll() is not None
        ):
            frontend = _start_frontend(project)
            _log(f"waiting for {dev_url}")
            _wait_for_url(dev_url, frontend, timeout=120)
        ended.clear()
        logs = phone.start(package_dir, env, logs, on_exit)

    def native(path: Path) -> bool:
        return path.suffix == phone.suffix or path.parent.name == phone.name

    def interesting(_change: object, path: str) -> bool:
        p = Path(path)
        if p.parent == project.root:
            return p.name == "pyproject.toml"
        if package_dir not in p.parents or _IGNORED_DIRS.intersection(p.parts):
            return False
        parts = p.relative_to(package_dir).parts
        # not the built page, nor what editors write next to a file
        return (
            parts[0] != "frontend"
            and not p.name.startswith(".")
            and p.suffix not in _TEMPORARY
        )

    def apply(paths: list[Path], key: str | None) -> None:
        """Bring the app up to date; raises if it cannot."""
        config = [p for p in paths if is_config_file(p, project.tauri_dir)]
        dependencies = any(p.name in _DEPENDENCIES for p in paths)
        kotlin = any(native(p) for p in paths)
        if config or dependencies or kotlin or key == "b":
            phone.ensure(rebuild=key == "b")
        cold = key or config or dependencies or kotlin or args.cold
        if cold or ended.is_set() or not phone.running(logs):
            what = ", ".join(sorted({p.name for p in paths}))
            _log(f"restarting: {what}" if what else "restarting")
            start()
        else:
            phone.push(package_dir, paths)
        if any(p.suffix == ".py" for p in paths) and project.ts_client is not None:
            gen_ts(project)

    signal.signal(signal.SIGTERM, on_sigterm)
    help_keys = f"{_dev.HELP}   b: build the {phone.artifact} again"
    try:
        if project.ts_client is not None and gen_ts(project) != 0:
            _log("warning: the TypeScript client was not generated")
        start()
        mode = "cold restart" if args.cold else "hot reload"
        _log(f"started {phone.package} on {phone.label}")
        _log(f"watching {package_dir} ({mode} on .py, cold restart on app config)")
        _log(help_keys)

        waiting: set[Path] = set()  # changed, but not on the device yet
        lost = False
        with _dev.Keys().listen() as keys:
            for changes in watch(
                project.root,
                package_dir,
                watch_filter=interesting,
                yield_on_timeout=True,
                rust_timeout=300,
            ):
                key = keys.pop()
                if key == "q":
                    return 0
                if key == "h":
                    _log(help_keys)
                if key not in ("r", "b"):
                    key = None
                waiting |= {Path(p) for _, p in changes}
                if not lost and logs is not None and logs.poll() is not None:
                    lost = not phone.connected()
                    if lost:
                        _log(
                            f"{phone.label} is gone: {phone.back}, the app will restart"
                        )
                    else:
                        logs = phone.follow(logs, on_exit)
                if lost:
                    if not phone.connected():
                        continue
                    lost, key = False, key or "r"
                    _log(f"{phone.label} is back")
                if key is None and (not waiting or not changes):
                    continue
                try:
                    if key is None and (error := _broken(waiting)):
                        phone.message(error)
                        continue
                    apply(sorted(waiting), key)
                    waiting.clear()
                except (AndroidError, CliError) as e:
                    lost = not phone.connected()
                    _log(
                        f"{phone.label} is gone: {phone.back}, the app will restart"
                        if lost
                        else f"{e}\n  Fix it and save again, or press r"
                    )
        return 0
    except KeyboardInterrupt:
        return 130
    finally:
        # started: the app runs what is in it again
        if logs is not None and phone.connected():
            phone.end()
        _stop(logs)
        _stop(frontend)


_TEMPORARY = {".swp", ".swx", ".tmp", ".bak", ".pyc", ".orig"}


def _capability_command(tauri_dir: Path, args: argparse.Namespace) -> int:
    if args.capability_command == "list":
        print("\n".join(_capability_lines(tauri_dir)))
        return 0
    path = capabilities.new_capability(
        tauri_dir,
        args.identifier,
        windows=args.window,
        permissions=args.permission,
        description=args.description,
        force=args.force,
    )
    _log(f"created {path}")
    return 0


def _permission_command(tauri_dir: Path, args: argparse.Namespace) -> int:
    if args.permission_command == "grant":
        changed = capabilities.grant(tauri_dir, args.capability, args.permission)
        _log(
            f"granted {args.permission} to {args.capability}"
            if changed
            else "already granted"
        )
    else:
        changed = capabilities.revoke(tauri_dir, args.capability, args.permission)
        _log(
            f"revoked {args.permission} from {args.capability}"
            if changed
            else "not granted"
        )
    return 0


def _subcommands(parser: argparse.ArgumentParser) -> dict[str, tuple[str, list[str]]]:
    """Top-level commands: name -> (help, long options, or nested command names)."""
    out: dict[str, tuple[str, list[str]]] = {}
    for action in parser._actions:  # pyright: ignore[reportPrivateUsage]
        if isinstance(action, argparse._SubParsersAction):  # pyright: ignore[reportPrivateUsage]
            helps = {a.dest: a.help or "" for a in action._choices_actions}  # pyright: ignore[reportPrivateUsage]
            for name, sub_parser in action.choices.items():
                nested = [
                    a
                    for a in sub_parser._actions  # pyright: ignore[reportPrivateUsage]
                    if isinstance(a, argparse._SubParsersAction)  # pyright: ignore[reportPrivateUsage]
                ]
                if nested:  # `capability new`: complete the nested command names
                    options = sorted(nested[0].choices)
                else:
                    options = sorted(
                        o
                        for o in sub_parser._option_string_actions  # pyright: ignore[reportPrivateUsage]
                        if o.startswith("--") and o != "--help"
                    )
                out[name] = (helps.get(name, ""), options)
    return out


def completion_script(parser: argparse.ArgumentParser, shell: str) -> str:
    """A completion script for `shell` (bash, zsh or fish): commands, then their options or nested commands."""
    commands = _subcommands(parser)
    names = " ".join(commands)
    if shell == "bash":
        cases = "\n".join(
            f'        {name}) COMPREPLY=( $(compgen -W "{" ".join(opts)}" -- "$cur") ) ;;'
            for name, (_, opts) in commands.items()
            if opts
        )
        return f"""_pytauri_next() {{
  local cur="${{COMP_WORDS[COMP_CWORD]}}"
  COMPREPLY=()
  if [ "$COMP_CWORD" -eq 1 ]; then
    COMPREPLY=( $(compgen -W "{names}" -- "$cur") )
    return
  fi
  case "${{COMP_WORDS[1]}}" in
{cases}
  esac
}}
complete -F _pytauri_next pytauri-next
"""
    if shell == "zsh":
        entries = "\n".join(
            "    '" + f"{name}:{help_text.replace(':', chr(92) + ':')}" + "'"
            for name, (help_text, _) in commands.items()
        )
        cases = "\n".join(
            f"      {name}) _arguments '*:option:({' '.join(opts)})' ;;"
            for name, (_, opts) in commands.items()
            if opts
        )
        return f"""#compdef pytauri-next
_pytauri_next() {{
  local -a commands
  commands=(
{entries}
  )
  if (( CURRENT == 2 )); then
    _describe 'command' commands
  else
    case $words[2] in
{cases}
    esac
  fi
}}
_pytauri_next "$@"
"""
    lines = [
        f"complete -c pytauri-next -n '__fish_use_subcommand' -a '{name}' -d {json.dumps(help_text)}"
        for name, (help_text, _) in commands.items()
    ]
    lines += [
        f"complete -c pytauri-next -n '__fish_seen_subcommand_from {name}' -l {opt[2:]}"
        for name, (_, opts) in commands.items()
        for opt in opts
    ]
    return "\n".join(lines) + "\n"
