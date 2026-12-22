"""`pytauri-next` command line.

- `pytauri-next dev`: run the app against the frontend dev server, with
  hot reload of Python commands (cold restart on config changes).
- `pytauri-next build`: build the frontend, then the Python sdist/wheel.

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
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

from watchfiles import watch

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # pyright: ignore[reportMissingImports]


# typed alias: `tomli` is only installed (and typed) on Python < 3.11
_toml: Callable[[str], dict[str, Any]] = tomllib.loads  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]


__all__ = ["Project", "is_config_file", "load_project", "main", "new"]

CONFIG_NAMES = ("app.toml", "Tauri.toml", "tauri.conf.json")
_IGNORED_DIRS = frozenset(
    {".git", ".venv", "venv", "node_modules", "target", "__pycache__", "dist"}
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


def _runner_cmd() -> list[str]:
    return [sys.executable, "-m", "pytauri_next_cli._runner"]


def dev(project: Project, *, cold: bool) -> int:  # noqa: C901
    """Run the app with the frontend dev server; hot reload `.py`, restart on config."""
    frontend = None
    runner: subprocess.Popen[str] | None = None

    def on_sigterm(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt  # run the cleanup below (closing the terminal, `kill`)

    signal.signal(signal.SIGTERM, on_sigterm)
    try:
        if project.before_dev is not None:
            _log(f"running `{project.before_dev.script}` in {project.before_dev.cwd}")
            frontend = _spawn(project.before_dev.script, project.before_dev.cwd)
            if project.before_dev.wait:
                if frontend.wait() != 0:
                    raise CliError("beforeDevCommand failed")
                frontend = None
        if project.dev_url is not None:
            _log(f"waiting for {project.dev_url}")
            _wait_for_url(project.dev_url, frontend, timeout=120)

        env = {
            **os.environ,
            "PYTAURI_NEXT_APP": project.app,
            "PYTAURI_NEXT_DEV_URL": project.dev_url or "",
            "PYTHONUNBUFFERED": "1",
        }

        def start() -> subprocess.Popen[str]:
            _log(f"starting {project.app}")
            return _spawn(
                _runner_cmd(), project.root, env, stdin=subprocess.PIPE, text=True
            )

        runner = start()
        mode = "cold restart" if cold else "hot reload"
        _log(f"watching {project.root} ({mode} on .py, cold restart on app config)")

        def interesting(_change: object, path: str) -> bool:
            p = Path(path)
            if _IGNORED_DIRS.intersection(p.parts):
                return False
            return p.suffix == ".py" or is_config_file(p, project.tauri_dir)

        watch_dirs = {project.root, project.tauri_dir}
        for changes in watch(
            *watch_dirs,
            watch_filter=interesting,
            yield_on_timeout=True,
            rust_timeout=500,
        ):
            code = runner.poll()
            if code is not None:
                _log(f"app exited with code {code}")
                return code
            if not changes:
                continue
            paths = sorted({Path(p) for _, p in changes})
            if cold or any(is_config_file(p, project.tauri_dir) for p in paths):
                _log("restarting: " + ", ".join(p.name for p in paths))
                _stop(runner)
                runner = start()
            else:
                assert runner.stdin is not None
                try:
                    runner.stdin.write(json.dumps([str(p) for p in paths]) + "\n")
                    runner.stdin.flush()
                except BrokenPipeError:
                    pass
        return 0
    except KeyboardInterrupt:
        return 130
    finally:
        _stop(runner)
        _stop(frontend)


# ---------------------------------------------------------------------------
# build


def build(project: Project) -> int:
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
    uv = shutil.which("uv")
    out_dir = project.root / "dist"
    # `uv build` defaults to the uv workspace root `dist/`, keep it in the project
    args = [uv, "build", "-o"] if uv else [sys.executable, "-m", "build", "--outdir"]
    _log(f"building {project.root} -> {out_dir}")
    return subprocess.run(
        [*args, str(out_dir), str(project.root)], check=False
    ).returncode


def bundle(project: Project, *, dmg: bool) -> int:
    """Build the app, then a standalone bundle with an embedded Python."""
    from pytauri_next_cli.bundle import BundleError, bundle_macos  # noqa: PLC0415

    code = build(project)
    if code != 0:
        return code
    wheels = sorted(
        (project.root / "dist").glob("*-py3-none-any.whl"),
        key=lambda p: p.stat().st_mtime,
    )
    if not wheels:
        raise CliError(f"no wheel found in {project.root / 'dist'}")
    if sys.platform != "darwin":
        raise CliError("`bundle` currently supports macOS only (.app and .dmg)")
    out_dir = project.root / "dist" / "bundle" / "macos"
    out_dir.mkdir(parents=True, exist_ok=True)
    _log(f"bundling {wheels[-1].name} with Python {project.python}")
    try:
        created = bundle_macos(
            entry=project.app,
            wheel=wheels[-1],
            tauri_config=_read_tauri_config(project.tauri_dir),
            tauri_dir=project.tauri_dir,
            python_version=project.python,
            out_dir=out_dir,
            dmg=dmg,
        )
    except BundleError as e:
        raise CliError(str(e)) from e
    for path in created:
        _log(f"created {path}")
    return 0


# ---------------------------------------------------------------------------
# new

_TEMPLATES = Path(__file__).parent / "templates"
_NAME_RE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
FRONTENDS = ("vanilla", "react", "vue", "svelte", "solid", "preact")
_JS_DEPENDENCIES = {
    "@tauri-apps/api": "^2.8",
    "tauri-plugin-pytauri-next-api": "^0.9.0",
}
_GITIGNORE = "\n# pytauri-next\n.venv/\n__pycache__/\nsrc-python/{package}/frontend/\n"


def _render(src: Path, dest: Path, values: dict[str, str]) -> None:
    """Copy `src` into `dest`: `*.tmpl` files get `{{key}}` replaced and lose their suffix."""
    for path in sorted(src.rglob("*")):
        if path.is_dir():
            continue
        parts = [
            values["package"] if p == "__package__" else p
            for p in path.relative_to(src).parts
        ]
        target = dest.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix != ".tmpl":
            shutil.copyfile(path, target)
            continue
        text = path.read_text("utf-8")
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        target.with_suffix("").write_text(text, "utf-8")


def _create_vite(dest: Path, frontend: str) -> None:
    npm = shutil.which("npm")
    if npm is None:
        raise CliError("npm is required to create the frontend (https://nodejs.org)")
    _log(f"creating the {frontend} frontend with create-vite")
    code = subprocess.run(
        [
            npm,
            "create",
            "-y",
            "vite@latest",
            dest.name,
            "--",
            "--template",
            f"{frontend}-ts",
        ],
        cwd=dest.parent,
        stdin=subprocess.DEVNULL,
        check=False,
    ).returncode
    if code != 0 or not (dest / "package.json").is_file():
        raise CliError("create-vite failed")


def new(
    name: str, dest: Path, frontend: str = "vanilla", *, create_vite: bool = True
) -> None:
    """Create a project: a create-vite frontend + the pytauri-next Python app.

    The frontend is generated by create-vite (`{frontend}-ts` template), then the
    Python package (`src-python/`), `pyproject.toml` and a demo of commands,
    channels and events for `frontend` are added on top.
    """
    if not _NAME_RE.fullmatch(name):
        raise CliError(
            f"invalid name {name!r}: use lowercase letters, digits and '-' (e.g. my-app)"
        )
    if frontend not in FRONTENDS:
        raise CliError(
            f"unknown frontend {frontend!r}, choose one of {', '.join(FRONTENDS)}"
        )
    if create_vite and dest.exists() and any(dest.iterdir()):
        raise CliError(f"{dest} already exists and is not empty")
    package = name.replace("-", "_")
    values = {"name": name, "package": package, "identifier": f"com.example.{name}"}

    if create_vite:
        dest.parent.mkdir(parents=True, exist_ok=True)
        _create_vite(dest, frontend)
    _render(_TEMPLATES / "python", dest, values)
    _render(_TEMPLATES / "frontend" / frontend, dest, values)

    package_json = dest / "package.json"
    data: dict[str, Any] = json.loads(package_json.read_text("utf-8"))
    data["name"] = name
    data.setdefault("dependencies", {}).update(_JS_DEPENDENCIES)
    package_json.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
    with (dest / ".gitignore").open("a", encoding="utf-8") as f:
        f.write(_GITIGNORE.format(package=package))


def main(argv: list[str] | None = None) -> int:
    """Entry point of the `pytauri-next` command."""
    parser = argparse.ArgumentParser(prog="pytauri-next")
    sub = parser.add_subparsers(dest="command", required=True)
    p_new = sub.add_parser(
        "new", help="create a new project (Python + Vite + TypeScript)"
    )
    p_new.add_argument("name", help="project name, e.g. my-app")
    p_new.add_argument(
        "--frontend",
        "-f",
        choices=FRONTENDS,
        default="vanilla",
        help="frontend framework",
    )
    p_new.add_argument("--dir", type=Path, help="target directory (default: ./NAME)")
    p_dev = sub.add_parser(
        "dev", help="run the app with the frontend dev server and hot reload"
    )
    p_dev.add_argument(
        "--cold", action="store_true", help="restart the app on every .py change"
    )
    sub.add_parser("build", help="build the frontend, then the sdist and wheel")
    p_bundle = sub.add_parser(
        "bundle",
        help="build a standalone app with an embedded Python (macOS: .app, .dmg)",
    )
    p_bundle.add_argument("--no-dmg", action="store_true", help="only build the .app")
    args = parser.parse_args(argv)

    try:
        if args.command == "new":
            dest: Path = args.dir or Path.cwd() / args.name
            new(args.name, dest, args.frontend)
            _log(f"created {dest}")
            print(
                "\nnext steps:\n"
                f"  cd {dest}\n"
                "  npm install\n"
                "  uv sync              # or: pip install -e . pytauri-next-cli\n"
                "  uv run pytauri-next dev"
            )
            return 0
        project = load_project(Path.cwd())
        if args.command == "dev":
            return dev(project, cold=args.cold)
        if args.command == "bundle":
            return bundle(project, dmg=not args.no_dmg)
        return build(project)
    except CliError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
