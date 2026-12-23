"""`pytauri-next new` and `pytauri-next init`: create a project, interactively or not.

`new` works like `create-tauri-app`: it asks for the project name, identifier,
package manager, UI template and flavor (TypeScript / JavaScript) unless given as
options, creates the frontend with create-vite, then adds the Python app.
`init` adds the Python app to an existing frontend project, like `tauri init`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

__all__ = [
    "FLAVORS",
    "MANAGERS",
    "TEMPLATES",
    "CreateError",
    "Manager",
    "detect_manager",
    "init",
    "new",
    "split_template",
]

_TEMPLATES = Path(__file__).parent / "templates"
_NAME_RE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
_IDENTIFIER_RE = re.compile(r"[A-Za-z][A-Za-z0-9-]*(\.[A-Za-z][A-Za-z0-9-]*)+")
_TS_RE = re.compile(r"\{\{ts:(.*?)\}\}")

TEMPLATES = ("vanilla", "react", "vue", "svelte", "solid", "preact")
FLAVORS = ("ts", "js")
_TEMPLATE_LABELS = {
    "vanilla": "Vanilla",
    "react": "React",
    "vue": "Vue",
    "svelte": "Svelte",
    "solid": "Solid",
    "preact": "Preact",
}
_JS_DEPENDENCIES = {
    # pyInvoke, Channel, events, windows and the built-in plugins' APIs
    "pytauri-next": "^0.1.0",
}
_GITIGNORE = "\n# pytauri-next\n.venv/\n__pycache__/\ntarget/\n{frontend}"
_ARTIFACTS = (
    "[tool.hatch.build]\n"
    "# the built frontend is not tracked by git, include it explicitly\n"
    'artifacts = ["src-python/{package}/frontend/"]\n'
)


class CreateError(Exception):
    """An error reported to the user without a traceback."""


@dataclass(frozen=True)
class Manager:
    """A JavaScript package manager."""

    name: str
    run: str
    """Prefix of a package.json script: `{run} dev` (npm needs `--` before its args)."""
    install: str
    add: str
    remove: str
    create: Sequence[str]
    """`create vite`, followed by the project name and `--template ...`."""

    def script(self, script: str, args: str = "") -> str:
        """The command running `script` with extra `args` passed to it."""
        command = self.run.format(script=script)
        if not args:
            return command.removesuffix(" --")
        return f"{command} {args}"


MANAGERS: dict[str, Manager] = {
    m.name: m
    for m in (
        Manager(
            "npm",
            "npm run {script} --",
            "npm install",
            "npm install",
            "npm uninstall",
            ("npm", "create", "-y", "vite@latest"),
        ),
        Manager(
            "pnpm",
            "pnpm {script}",
            "pnpm install",
            "pnpm add",
            "pnpm remove",
            ("pnpm", "create", "vite@latest"),
        ),
        Manager(
            "yarn",
            "yarn {script}",
            "yarn",
            "yarn add",
            "yarn remove",
            ("yarn", "create", "vite"),
        ),
        Manager(
            "bun",
            "bun run {script}",
            "bun install",
            "bun add",
            "bun remove",
            ("bun", "create", "vite@latest"),
        ),
    )
}


def detect_manager(directory: Path) -> Manager:
    """The package manager of a frontend project, from its lockfile (default: npm)."""
    lockfiles = {
        "pnpm-lock.yaml": "pnpm",
        "yarn.lock": "yarn",
        "bun.lock": "bun",
        "bun.lockb": "bun",
        "package-lock.json": "npm",
    }
    for d in (directory, *directory.parents):
        for lockfile, name in lockfiles.items():
            if (d / lockfile).is_file():
                return MANAGERS[name]
    return MANAGERS["npm"]


def _default_manager() -> str:
    """The manager that runs this command (`npm_config_user_agent`), else npm."""
    import os  # noqa: PLC0415

    agent = os.environ.get("npm_config_user_agent", "")  # noqa: SIM112, set lowercase by npm
    for name in MANAGERS:
        if agent.startswith(name + "/"):
            return name
    return (
        "npm"
        if shutil.which("npm")
        else next((n for n in MANAGERS if shutil.which(n)), "npm")
    )


def split_template(template: str) -> tuple[str, str]:
    """`react-ts` -> (`react`, `ts`); `react` -> (`react`, `js`), like create-vite."""
    base, _, flavor = template.partition("-")
    if base not in TEMPLATES or flavor not in ("", "ts"):
        choices = ", ".join(f"{t}, {t}-ts" for t in TEMPLATES)
        raise CreateError(f"unknown template {template!r}, choose one of: {choices}")
    return base, flavor or "js"


# --- prompts ------------------------------------------------------------------


def _interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _ask_text(
    message: str, default: str, validate: Callable[[str], bool | str] | None = None
) -> str:
    import questionary  # noqa: PLC0415

    answer = questionary.text(message, default=default, validate=validate).ask()
    if answer is None:  # Ctrl-C
        raise KeyboardInterrupt
    return str(answer)


def _ask_select(message: str, choices: list[tuple[str, str]], default: str) -> str:
    """`choices`: (value, label) pairs."""
    import questionary  # noqa: PLC0415

    answer = questionary.select(
        message,
        choices=[questionary.Choice(label, value=value) for value, label in choices],
        default=default,
    ).ask()
    if answer is None:
        raise KeyboardInterrupt
    return str(answer)


def _ask_confirm(message: str, *, default: bool) -> bool:
    import questionary  # noqa: PLC0415

    answer = questionary.confirm(message, default=default).ask()
    if answer is None:
        raise KeyboardInterrupt
    return bool(answer)


def _validate_name(name: str) -> bool | str:
    if not _NAME_RE.fullmatch(name):
        return "use lowercase letters, digits and '-' (e.g. my-app)"
    if name.replace("-", "_") in getattr(sys, "stdlib_module_names", ()):
        return f"`{name}` is a module of Python's standard library, pick another name"
    return True


def _validate_identifier(identifier: str) -> bool | str:
    return bool(_IDENTIFIER_RE.fullmatch(identifier)) or (
        "use a reverse domain name, e.g. com.example.my-app"
    )


def _check(valid: bool | str, what: str, value: str) -> None:
    if valid is not True:
        raise CreateError(f"invalid {what} {value!r}: {valid}")


# --- rendering ----------------------------------------------------------------


def _render(src: Path, dest: Path, values: dict[str, str], *, flavor: str) -> None:
    """Copy `src` into `dest`: `*.tmpl` files get `{{key}}` replaced and lose their suffix.

    `{{ts:...}}` keeps `...` for TypeScript and drops it for JavaScript, where
    `.ts` / `.tsx` files become `.js` / `.jsx`.
    """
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
        text = _TS_RE.sub(r"\1" if flavor == "ts" else "", text)
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        target = target.with_suffix("")
        if flavor == "js" and target.suffix in (".ts", ".tsx"):
            target = target.with_suffix(".js" if target.suffix == ".ts" else ".jsx")
        target.write_text(text, "utf-8")


def _toml_str(value: str) -> str:
    return json.dumps(value)  # a JSON string is a valid TOML basic string


def _python_app(
    dest: Path,
    *,
    name: str,
    identifier: str,
    title: str,
    dev_url: str,
    before_dev: str,
    before_build: str,
    frontend: str,
) -> str:
    """Add the Python app (`src-python/<package>/`, `pyproject.toml`); returns the package."""
    package = name.replace("-", "_")
    values = {
        "name": name,
        "package": package,
        "identifier": identifier,
        "title": _toml_str(title)[1:-1],
        "dev_url": _toml_str(dev_url)[1:-1],
        "before_dev": _toml_str(before_dev)[1:-1],
        "before_build": _toml_str(before_build)[1:-1],
        "hatch_frontend": frontend,
    }
    _render(_TEMPLATES / "python", dest, values, flavor="ts")
    return package


def _add_fastapi(dest: Path, name: str, package: str) -> None:
    """Add a FastAPI server (`server.py`), started and stopped with the app."""
    _render(
        _TEMPLATES / "fastapi", dest, {"name": name, "package": package}, flavor="ts"
    )
    pyproject = dest / "pyproject.toml"
    text = pyproject.read_text("utf-8")
    deps = '    "anyio >= 4",\n'
    assert deps in text
    text = text.replace(
        deps, deps + '    "fastapi >= 0.115",\n    "uvicorn >= 0.30",\n'
    )
    pyproject.write_text(text, "utf-8")
    init = dest / "src-python" / package / "__init__.py"
    text = init.read_text("utf-8")
    for old, new in (
        (
            "# finds app.toml",
            "from .server import TOKEN, URL, serve\n\n# finds app.toml",
        ),
        (
            "# --- Python -> frontend: streaming",
            "class Api(BaseModel):\n    url: str\n    token: str\n\n\n"
            "@commands.command()\n"
            "async def api() -> Api:\n"
            '    """`pyInvoke("api")`: where the FastAPI server of `server.py` listens."""\n'
            "    return Api(url=URL, token=TOKEN)\n\n\n"
            "# --- Python -> frontend: streaming",
        ),
        ("background=[ticker]", "background=[ticker, serve]"),
    ):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    init.write_text(text, "utf-8")


def _add_mobile(dest: Path, name: str, package: str, identifier: str) -> None:
    """Make the project a mobile app: Rust `src-tauri/` (mobile entry), Python on `pytauri` only."""
    _render(
        _TEMPLATES / "mobile",
        dest,
        {"name": name, "package": package, "identifier": identifier, "title": name},
        flavor="ts",
    )
    pyproject = dest / "pyproject.toml"
    text = pyproject.read_text("utf-8")
    desktop = '    "pytauri-next-wheel >= 0.9.8",  # brings pytauri-next\n'
    assert text.count(desktop) == 1, desktop
    text = text.replace(
        desktop,
        '    "pytauri-next >= 0.9.8",  # the pytauri API; mobile has no desktop wheel\n',
    )
    text = text.replace("A desktop app built", "A mobile app built")
    pyproject.write_text(text, "utf-8")


def _add_js_dependencies(package_json: Path, name: str | None) -> None:
    data: dict[str, Any] = json.loads(package_json.read_text("utf-8"))
    if name is not None:
        data["name"] = name
    data.setdefault("dependencies", {}).update(_JS_DEPENDENCIES)
    # `pytauri-next gen-ts`: JSON schemas of the commands -> TypeScript types
    data.setdefault("devDependencies", {})["json-schema-to-typescript"] = "^15"
    package_json.write_text(json.dumps(data, indent=2) + "\n", "utf-8")


def _create_vite(dest: Path, manager: Manager, template: str) -> None:
    exe = shutil.which(manager.create[0])
    if exe is None:
        raise CreateError(f"{manager.name} is required to create the frontend")
    args = [exe, *manager.create[1:], dest.name]
    # npm passes the options after `--` to create-vite
    args += (
        ["--", "--template", template]
        if manager.name == "npm"
        else ["--template", template]
    )
    print(
        f"\033[36m[pytauri-next]\033[0m creating the {template} frontend with create-vite",
        file=sys.stderr,
        flush=True,
    )
    # its "now run `<pm> dev`" advice does not apply: hide its output unless it fails
    result = subprocess.run(
        args,
        cwd=dest.parent,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not (dest / "package.json").is_file():
        sys.stderr.write(result.stdout + result.stderr)
        raise CreateError("create-vite failed")


# --- new ------------------------------------------------------------------------


def new(  # noqa: C901, PLR0912
    name: str | None = None,
    directory: Path | None = None,
    *,
    manager: str | None = None,
    template: str | None = None,
    identifier: str | None = None,
    fastapi: bool | None = None,
    mobile: bool = False,
    yes: bool = False,
    force: bool = False,
    create_vite: bool = True,
) -> tuple[Path, Manager]:
    """Create a project; asks for what is not given when run in a terminal (not `yes`).

    Returns the project directory and its package manager.
    """
    ask = _interactive() and not yes

    if name is None:
        name = (
            _ask_text("Project name", "pytauri-app", _validate_name)
            if ask
            else "pytauri-app"
        )
    _check(_validate_name(name), "project name", name)
    dest = directory or Path.cwd() / name

    # without create-vite (tests), `dest` already holds the frontend
    if create_vite and dest.exists() and any(dest.iterdir()):
        if not force and not (
            ask
            and _ask_confirm(
                f"{dest} is not empty, remove its files and continue?", default=False
            )
        ):
            raise CreateError(f"{dest} is not empty (use --force to overwrite it)")
        shutil.rmtree(dest)

    if identifier is None:
        default = f"com.{name}.app"
        identifier = (
            _ask_text("Identifier", default, _validate_identifier) if ask else default
        )
    _check(_validate_identifier(identifier), "identifier", identifier)

    if manager is None:
        available = [m for m in MANAGERS if shutil.which(m)] or ["npm"]
        default = _default_manager()
        manager = (
            _ask_select(
                "Choose your package manager", [(m, m) for m in available], default
            )
            if ask
            else default
        )
    if manager not in MANAGERS:
        raise CreateError(
            f"unknown package manager {manager!r}, choose one of {', '.join(MANAGERS)}"
        )
    pm = MANAGERS[manager]

    if template is None:
        if ask:
            base = _ask_select(
                "Choose your UI template",
                [(t, _TEMPLATE_LABELS[t]) for t in TEMPLATES],
                "vanilla",
            )
            flavor = _ask_select(
                "Choose your UI flavor",
                [("ts", "TypeScript"), ("js", "JavaScript")],
                "ts",
            )
        else:
            base, flavor = "vanilla", "ts"
    else:
        base, flavor = split_template(template)

    if fastapi is None:
        fastapi = ask and _ask_confirm(
            "Add a FastAPI server (HTTP API inside the app)?", default=False
        )

    package = name.replace("-", "_")
    if create_vite:
        dest.parent.mkdir(parents=True, exist_ok=True)
        _create_vite(dest, pm, f"{base}-ts" if flavor == "ts" else base)
    _python_app(
        dest,
        name=name,
        identifier=identifier,
        title=name,
        dev_url="http://localhost:1420",
        before_dev=pm.script("dev", "--port 1420 --strictPort"),
        before_build=pm.script(
            "build", f"--outDir src-python/{package}/frontend --emptyOutDir"
        ),
        frontend=_ARTIFACTS.format(package=package),
    )
    _render(
        _TEMPLATES / "frontend" / base,
        dest,
        {"name": name, "package": package},
        flavor=flavor,
    )
    if fastapi:
        _add_fastapi(dest, name, package)
    if mobile:
        _add_mobile(dest, name, package, identifier or f"com.{name}.app")
    _add_js_dependencies(dest / "package.json", name)
    if pm.name == "yarn":
        # like create-tauri-app: Plug'n'Play breaks TypeScript's type lookup
        (dest / ".yarnrc.yml").write_text("nodeLinker: node-modules\n", "utf-8")
    with (dest / ".gitignore").open("a", encoding="utf-8") as f:
        f.write(_GITIGNORE.format(frontend=f"src-python/{package}/frontend/\n"))
    return dest, pm


# --- init -----------------------------------------------------------------------


def init(
    directory: Path,
    *,
    app_name: str | None = None,
    window_title: str | None = None,
    frontend_dist: str | None = None,
    dev_url: str | None = None,
    before_dev_command: str | None = None,
    before_build_command: str | None = None,
    identifier: str | None = None,
    ci: bool = False,
    force: bool = False,
) -> Path:
    """Add the Python app to the existing frontend project in `directory`."""
    package_json = directory / "package.json"
    if not package_json.is_file():
        raise CreateError(
            f"no package.json in {directory}: run `pytauri-next new` instead"
        )
    if (directory / "pyproject.toml").exists() and not force:
        raise CreateError(
            f"{directory / 'pyproject.toml'} already exists (use --force)"
        )
    ask = _interactive() and not ci
    pm = detect_manager(directory)
    data: dict[str, Any] = json.loads(package_json.read_text("utf-8"))
    default_name = re.sub(
        r"[^a-z0-9-]+", "-", str(data.get("name") or directory.name).lower()
    ).strip("-")
    if _validate_name(default_name) is not True:
        default_name = (
            f"{default_name}-app" if _NAME_RE.fullmatch(default_name) else "pytauri-app"
        )

    def value(
        given: str | None,
        message: str,
        default: str,
        validate: Callable[[str], bool | str] | None = None,
    ) -> str:
        if given is not None:
            return given
        return _ask_text(message, default, validate) if ask else default

    name = value(app_name, "What is your app name?", default_name, _validate_name)
    _check(_validate_name(name), "app name", name)
    title = value(window_title, "What should the window title be?", name)
    dist = value(
        frontend_dist,
        "Where are your web assets (HTML/CSS/JS) located, relative to the project?",
        "dist",
    )
    url = value(dev_url, "What is the url of your dev server?", "http://localhost:5173")
    before_dev = value(
        before_dev_command, "What is your frontend dev command?", pm.script("dev")
    )
    before_build = value(
        before_build_command, "What is your frontend build command?", pm.script("build")
    )
    ident = identifier or f"com.{name}.app"
    _check(_validate_identifier(ident), "identifier", ident)

    dist_path = Path(dist)
    if dist_path.is_absolute() or ".." in dist_path.parts:
        raise CreateError(f"the web assets must be inside the project, got {dist!r}")
    package = _python_app(
        directory,
        name=name,
        identifier=ident,
        title=title,
        dev_url=url,
        before_dev=before_dev,
        before_build=before_build,
        frontend=_ARTIFACTS.format(package=name.replace("-", "_")),
    )
    # `build` copies the built frontend into the package (`frontend-dist`)
    pyproject = directory / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text("utf-8").replace(
            "[tool.pytauri-next]\n",
            f"[tool.pytauri-next]\nfrontend-dist = {_toml_str(dist_path.as_posix())}\n",
            1,
        ),
        "utf-8",
    )
    _add_js_dependencies(package_json, None)
    with (directory / ".gitignore").open("a", encoding="utf-8") as f:
        f.write(_GITIGNORE.format(frontend=f"src-python/{package}/frontend/\n"))
    return directory / "src-python" / package
