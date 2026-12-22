import importlib
import json
import os
import subprocess
import sys
from collections import UserDict
from pathlib import Path
from typing import Any

import pytest
from pytauri_next_cli._runner import hot_reload
from pytauri_next_cli.bundle import sitecustomize_source
from pytauri_next_cli.cli import CliError, is_config_file, load_project, new


class Registry(UserDict[str, Any]):
    """Stand-in for `pytauri.ipc.Commands`."""


def test_hot_reload_keeps_live_registry(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setattr(sys, "modules", dict(sys.modules))
    monkeypatch.syspath_prepend(str(tmp_path))
    # the registry class must survive the reload, like `pytauri.ipc.Commands`
    monkeypatch.setitem(sys.modules, "registry_mod", type(sys)("registry_mod"))
    sys.modules["registry_mod"].Registry = Registry  # type: ignore[attr-defined]

    app = tmp_path / "hot_app.py"
    app.write_text(
        "from registry_mod import Registry\n"
        "commands = Registry()\n"
        "commands['greet'] = lambda: 'v1'\n"
    )
    hot_app = importlib.import_module("hot_app")

    live = hot_app.commands
    app.write_text(
        "from registry_mod import Registry\n"
        "commands = Registry()\n"
        "commands['greet'] = lambda: 'v2'\n"
        "commands['added'] = lambda: 'new'\n"
    )
    assert hot_reload([app], (Registry,)) == ["hot_app"]
    assert hot_app.commands is live  # same object the invoke handler holds
    assert live["greet"]() == "v2"
    assert live["added"]() == "new"

    assert hot_reload([tmp_path / "not_imported.py"], (Registry,)) == []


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


def test_new(tmp_path: Path) -> None:
    dest = tmp_path / "my-app"
    # what create-vite leaves (skipped here: no network in unit tests)
    (dest / "src").mkdir(parents=True)
    (dest / "package.json").write_text(
        '{"name": "my-app", "dependencies": {"react": "^19"}}'
    )
    (dest / ".gitignore").write_text("node_modules\n")
    new("my-app", dest, "react", create_vite=False)

    assert not list(dest.rglob("*.tmpl"))
    pkg = dest / "src-python" / "my_app"
    assert (pkg / "icons" / "icon.png").is_file()
    assert (pkg / "app.toml").is_file()
    assert not (pkg / "Tauri.toml").exists()
    assert "{{" not in (pkg / "__init__.py").read_text()
    app_tsx = (dest / "src" / "App.tsx").read_text()
    assert "<h1>my-app</h1>" in app_tsx
    assert 'listen<{ time: string }>("tick"' in app_tsx
    package_json = json.loads((dest / "package.json").read_text())
    assert package_json["dependencies"]["react"] == "^19"  # kept
    assert "tauri-plugin-pytauri-next-api" in package_json["dependencies"]
    assert "src-python/my_app/frontend/" in (dest / ".gitignore").read_text()

    # the generated project is understood by `dev` / `build`
    project = load_project(dest)
    assert project.app == "my_app:main"
    assert project.tauri_dir == pkg.resolve()
    assert project.frontend_dir == dest.resolve()
    assert project.dev_url == "http://localhost:1420"
    assert project.before_build is not None
    assert "--outDir src-python/my_app/frontend" in project.before_build.script

    with pytest.raises(CliError):
        new("My_App", tmp_path / "bad", create_vite=False)
    with pytest.raises(CliError):
        new("ok", tmp_path / "ok", "angular", create_vite=False)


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
