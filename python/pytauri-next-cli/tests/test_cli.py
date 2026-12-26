import json
import os
import subprocess
import sys
from collections import UserDict
from pathlib import Path
from typing import Any

import pytest
from pytauri_next_cli._gents import events_client, events_schema
from pytauri_next_cli.bundle import (
    _drop_libpython,  # pyright: ignore[reportPrivateUsage]
    _prune,  # pyright: ignore[reportPrivateUsage]
    sitecustomize_source,
)
from pytauri_next_cli.cli import build_parser, is_config_file, load_project, main
from pytauri_next_cli.create import CreateError, init, new
from pytauri_next_cli.tools import ToolError, add_plugin, remove_plugin


class Registry(UserDict[str, Any]):
    """Stand-in for `pytauri.ipc.Commands`."""


def test_is_config_file(tmp_path: Path) -> None:
    assert is_config_file(tmp_path / "app.toml", tmp_path)
    assert is_config_file(tmp_path / "Tauri.toml", tmp_path)
    assert is_config_file(tmp_path / "tauri.macos.conf.json", tmp_path)
    assert is_config_file(tmp_path / "capabilities" / "default.toml", tmp_path)
    assert not is_config_file(tmp_path / "app.py", tmp_path)
    assert not is_config_file(tmp_path / "pkg" / "capabilities.py", tmp_path)


def test_load_project(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}")
    root = tmp_path / "python"
    tauri_dir = root / "src" / "my_app"
    tauri_dir.mkdir(parents=True)
    (root / "pyproject.toml").write_text('[tool.pytauri-next]\napp = "my_app:main"\n')
    (tauri_dir / "app.toml").write_text(
        '[build]\ndevUrl = "http://localhost:1420"\n'
        'beforeDevCommand = "pnpm dev"\n'
        'beforeBuildCommand = { script = "pnpm build", cwd = "web" }\n'
    )

    project = load_project(tauri_dir)  # found from a subdirectory
    assert project.root == root.resolve()
    assert project.tauri_dir == tauri_dir.resolve()
    assert project.frontend_dir == tmp_path.resolve()  # nearest package.json
    assert project.dev_url == "http://localhost:1420"
    assert project.before_dev is not None
    assert project.before_dev.script == "pnpm dev"
    assert project.before_dev.cwd == tmp_path.resolve()
    assert project.before_build is not None
    assert project.before_build.cwd == tmp_path.resolve() / "web"


def _vite_stub(dest: Path, framework: str) -> None:
    """What create-vite leaves (skipped here: no network in unit tests)."""
    (dest / "src").mkdir(parents=True)
    (dest / "package.json").write_text(
        f'{{"name": "x", "dependencies": {{"{framework}": "^1"}}}}'
    )
    (dest / ".gitignore").write_text("node_modules\n")


def test_new(tmp_path: Path) -> None:
    dest = tmp_path / "my-app"
    _vite_stub(dest, "react")
    new(
        "my-app", dest, template="react-ts", manager="pnpm", yes=True, create_vite=False
    )

    assert not list(dest.rglob("*.tmpl"))
    pkg = dest / "src-python" / "my_app"
    assert (pkg / "icons" / "icon.png").is_file()
    assert (pkg / "app.toml").is_file()
    assert not (pkg / "Tauri.toml").exists()
    assert "{{" not in (pkg / "__init__.py").read_text()
    assert 'identifier = "com.my-app.app"' in (pkg / "app.toml").read_text()
    app_tsx = (dest / "src" / "App.tsx").read_text()
    assert "<h1>my-app</h1>" in app_tsx
    assert 'listen<{ time: string }>("tick"' in app_tsx
    assert "{{ts:" not in app_tsx
    # one page for all: its shape is in the CSS that create-vite's page imports
    assert "@media (max-width: 600px)" in (dest / "src" / "index.css").read_text()
    assert "export const pages" in (dest / "src" / "shell.ts").read_text()
    package_json = json.loads((dest / "package.json").read_text())
    assert package_json["name"] == "my-app"
    assert package_json["dependencies"]["react"] == "^1"  # kept
    assert "pytauri-next" in package_json["dependencies"]
    assert not any(d.startswith("@tauri-apps") for d in package_json["dependencies"])
    assert "src-python/my_app/frontend/" in (dest / ".gitignore").read_text()
    assert (
        'artifacts = ["src-python/my_app/frontend/"]'
        in (dest / "pyproject.toml").read_text()
    )

    # the generated project is understood by `dev` / `build`
    project = load_project(dest)
    assert project.app == "my_app:main"
    assert project.tauri_dir == pkg.resolve()
    assert project.frontend_dir == dest.resolve()
    assert project.dev_url == "http://localhost:1420"
    assert project.before_dev is not None
    assert project.before_dev.script == "pnpm dev --port 1420 --strictPort"
    assert project.before_build is not None
    assert project.before_build.script == (
        "pnpm build --outDir src-python/my_app/frontend --emptyOutDir"
    )

    with pytest.raises(CreateError):
        new("My_App", tmp_path / "bad", yes=True, create_vite=False)
    with pytest.raises(CreateError, match="standard library"):
        new("json", tmp_path / "json", yes=True, create_vite=False)
    with pytest.raises(CreateError):
        new("ok", tmp_path / "ok", template="angular", yes=True, create_vite=False)
    with pytest.raises(CreateError):
        new("ok", tmp_path / "ok", identifier="nope", yes=True, create_vite=False)


def test_new_javascript_flavor(tmp_path: Path) -> None:
    for framework, source in [
        ("vanilla", "src/main.js"),
        ("react", "src/App.jsx"),
        ("vue", "src/App.vue"),
        ("svelte", "src/App.svelte"),
    ]:
        dest = tmp_path / framework
        _vite_stub(dest, framework)
        new(
            framework,
            dest,
            template=framework,
            manager="npm",
            yes=True,
            create_vite=False,
        )
        text = (dest / source).read_text()
        for ts_only in ("<string>", "<number>", 'lang="ts"', ": SubmitEvent", "!;"):
            assert ts_only not in text, (framework, ts_only)
        assert "api.greet(" in text
        shell = (dest / "src" / "shell.js").read_text()
        assert "{{" not in shell
        assert ": string" not in shell
        # only the generated TypeScript client (Vite compiles it in JavaScript projects too)
        assert {p.name for p in dest.rglob("*.ts")} == {
            "apiClient.ts",
            "_apiTypes.d.ts",
        }
        assert (
            "npm run dev -- --port 1420"
            in (dest / "src-python" / framework / "app.toml").read_text()
        )


def test_init(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text('{"name": "@acme/My Site"}')
    (tmp_path / "pnpm-lock.yaml").write_text("")
    app_dir = init(tmp_path, ci=True)
    assert app_dir == tmp_path / "src-python" / "acme-my-site".replace("-", "_")
    app_toml = (app_dir / "app.toml").read_text()
    assert 'beforeDevCommand = "pnpm dev"' in app_toml
    assert 'devUrl = "http://localhost:5173"' in app_toml
    pyproject = (tmp_path / "pyproject.toml").read_text()
    assert 'frontend-dist = "dist"' in pyproject
    assert 'artifacts = ["src-python/acme_my_site/frontend/"]' in pyproject
    project = load_project(tmp_path)
    assert project.app == "acme_my_site:main"
    assert project.frontend_dist == (tmp_path / "dist").resolve()
    assert project.target == tmp_path.resolve() / "target"
    with pytest.raises(CreateError):  # pyproject.toml exists
        init(tmp_path, ci=True)
    with pytest.raises(CreateError):
        init(tmp_path / "nowhere", ci=True)


def test_add_remove_plugin(tmp_path: Path) -> None:
    app_toml = tmp_path / "app.toml"
    app_toml.write_text('productName = "x"\n\n[plugins.opener]\n')
    add_plugin("fs", app_toml, tmp_path)  # no package.json: config only
    add_plugin("fs", app_toml, tmp_path)  # once
    assert app_toml.read_text().count("[plugins.fs]") == 1
    app_toml.write_text(app_toml.read_text() + "requireLiteralLeadingDot = false\n")
    remove_plugin("fs", app_toml, tmp_path)
    add_plugin("store", app_toml, tmp_path)  # a Python plugin of pytauri-next
    assert "[plugins.store]" in app_toml.read_text()
    remove_plugin("store", app_toml, tmp_path)
    with pytest.raises(ToolError, match="unknown plugin"):
        add_plugin("nope", app_toml, tmp_path)
    assert app_toml.read_text() == 'productName = "x"\n\n[plugins.opener]\n'


def test_build_parser() -> None:
    args = build_parser().parse_args(
        [
            "dev",
            "-c",
            '{"app": {"withGlobalTauri": true}}',
            "--no-watch",
            "--",
            "--flag",
            "x",
        ]
    )
    assert args.config == [{"app": {"withGlobalTauri": True}}]
    assert args.no_watch
    assert args.args == ["--flag", "x"]
    args = build_parser().parse_args(
        ["new", "my-app", "-m", "bun", "-t", "solid-ts", "-y"]
    )
    assert (args.name, args.manager, args.template, args.yes) == (
        "my-app",
        "bun",
        "solid-ts",
        True,
    )
    args = build_parser().parse_args(["build", "-b", "app,dmg"])
    assert args.bundles == ["app", "dmg"]
    assert main(["new", "Bad Name", "-y"]) == 1
    # older commands: every app runs on phones now
    assert main(["new", "Bad Name", "-y", "--mobile"]) == 1


def test_sitecustomize_autorun(tmp_path: Path) -> None:
    (tmp_path / "fake_app.py").write_text(
        "def main():\n    print('APP RAN')\n    return 7\n"
    )
    (tmp_path / "sitecustomize.py").write_text(sitecustomize_source("fake_app:main"))
    env = {**os.environ, "PYTHONPATH": str(tmp_path)}

    # no arguments (how the bundle executable is started): runs the app
    bare = subprocess.run(
        [sys.executable],
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env=env,
    )
    assert bare.returncode == 7
    assert "APP RAN" in bare.stdout

    # `python -c ...` (e.g. multiprocessing workers): does not
    c = subprocess.run(
        [sys.executable, "-c", "print('normal')"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert c.returncode == 0
    assert c.stdout.strip() == "normal"


def test_prune_site_packages(tmp_path: Path) -> None:
    for name in [
        "pkg/__init__.py",
        "pkg/core.so",
        "pkg/tests/test_x.py",
        "pkg/__init__.pyi",
        "pkg/py.typed",
        "pkg/_speedups.c",
        "pkg-1.0.dist-info/entry_points.txt",
    ]:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("")
    _prune(tmp_path)
    left = sorted(
        p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()
    )
    assert left == [
        "pkg-1.0.dist-info/entry_points.txt",
        "pkg/__init__.py",
        "pkg/core.so",
    ]


def test_drop_libpython(tmp_path: Path) -> None:
    exe = tmp_path / "app"
    lib = tmp_path / "lib"
    module = lib / "python3.14" / "site-packages" / "x.so"
    module.parent.mkdir(parents=True)
    for users, kept in [((b"", b""), False), ((b"/", b""), True), ((b"", b"/"), True)]:
        for name in ("libpython3.14.so.1.0", "libpython3.so"):
            (lib / name).write_bytes(b"\0libpython3.14.so.1.0\0")  # its own name
        for path, user in zip((exe, module), users):
            path.write_bytes(b"\x7fELF" + (user and b"../lib/libpython3.14.so.1.0"))
        _drop_libpython(lib, exe)
        assert (lib / "libpython3.14.so.1.0").is_file() is kept
        assert (lib / "libpython3.so").is_file() is kept


def test_new_fastapi(tmp_path: Path) -> None:
    dest = tmp_path / "api-app"
    _vite_stub(dest, "vanilla")
    new(
        "api-app",
        dest,
        template="vanilla-ts",
        manager="npm",
        fastapi=True,
        yes=True,
        create_vite=False,
    )
    pkg = dest / "src-python" / "api_app"
    server = (pkg / "server.py").read_text()
    assert 'FastAPI(title="api-app"' in server
    init = (pkg / "__init__.py").read_text()
    assert "from .server import TOKEN, URL, serve" in init
    assert "background=[ticker, serve]" in init
    assert '"fastapi >= 0.115"' in (dest / "pyproject.toml").read_text()
    compile(init, "__init__.py", "exec")
    compile(server, "server.py", "exec")


def test_gen_ts_events() -> None:
    pydantic = pytest.importorskip("pydantic")

    class Tick(pydantic.BaseModel):
        count: int

    schema = events_schema({"tick": Tick, "tock": Tick})
    assert schema["required"] == ["tick", "tock"]
    assert schema["properties"]["tick"] == {"$ref": "#/$defs/Tick"}
    assert "Tick" in schema["$defs"]
    assert 'from "pytauri-next"' in events_client("pytauri-next")
    assert 'from "@tauri-apps/api/event"' in events_client()


def test_changelog_notes(tmp_path: Path) -> None:
    from pytauri_next_cli.cli import changelog_notes  # noqa: PLC0415

    log = tmp_path / "CHANGELOG.md"
    log.write_text(
        "# Changelog\n\n## [Unreleased]\n\n- soon\n\n## [1.2.0] - 2026-12-01\n\n"
        "### Added\n\n- History page\n\n## v1.1.0\n\n- older\n",
        "utf-8",
    )
    assert changelog_notes(log, "1.2.0") == "### Added\n\n- History page"
    assert changelog_notes(log, "1.1.0") == "- older"
    assert changelog_notes(log, "9.9.9") == ""
    assert changelog_notes(tmp_path / "missing.md", "1.2.0") == ""


def test_windows_sign_command(tmp_path: Path) -> None:
    from pytauri_next_cli.bundle import (  # noqa: PLC0415
        BundleError,
        _windows_signer,  # pyright: ignore[reportPrivateUsage]
    )

    log = tmp_path / "signed.txt"
    script = f"import sys; open({str(log)!r}, 'a').write(sys.argv[1] + '\\n')"
    config = {
        "bundle": {
            "windows": {
                "signCommand": {"cmd": sys.executable, "args": ["-c", script, "%1"]}
            }
        }
    }
    sign = _windows_signer(config)
    sign(tmp_path / "My App.exe")
    assert log.read_text().strip() == str(tmp_path / "My App.exe")
    with pytest.raises(BundleError, match="%1"):
        _windows_signer({"bundle": {"windows": {"signCommand": "tool sign"}}})


def test_test_command_passes_options_to_pytest(
    monkeypatch: Any, tmp_path: Path
) -> None:
    from pytauri_next_cli import cli  # noqa: PLC0415

    seen: list[list[str]] = []
    monkeypatch.setattr(cli.subprocess, "call", lambda cmd, **_: seen.append(cmd) or 0)
    from unittest.mock import MagicMock  # noqa: PLC0415

    monkeypatch.setattr(cli, "load_project", lambda *_a, **_k: MagicMock(root=tmp_path))
    assert cli.main(["test", "-k", "greet", "-x"]) == 0
    assert seen[0][-3:] == ["-k", "greet", "-x"]


def test_free_threaded_detection(tmp_path: Path) -> None:
    """A stand-in interpreter that reports `Py_GIL_DISABLED=1` is refused by the bundler."""
    import sysconfig  # noqa: PLC0415

    from pytauri_next_cli import bundle  # noqa: PLC0415

    if sys.platform == "win32":
        pytest.skip("POSIX stand-in script")
    fake = tmp_path / "python3.14t"
    fake.write_text("#!/bin/sh\necho 1\n", "utf-8")
    fake.chmod(0o755)
    assert bundle._free_threaded(fake) is True
    gil_disabled = int(sysconfig.get_config_var("Py_GIL_DISABLED") or 0)
    assert bundle._free_threaded(Path(sys.executable)) is (gil_disabled == 1)
