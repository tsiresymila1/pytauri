import importlib
import sys
from collections import UserDict
from pathlib import Path
from typing import Any

import pytest
from pytauri_next_cli._runner import hot_reload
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
    (tauri_dir / "Tauri.toml").write_text(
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
    new("my-app", dest)

    assert not list(dest.rglob("*.tmpl"))
    assert (dest / ".gitignore").is_file()
    assert (dest / "src" / "my_app" / "icons" / "icon.png").is_file()
    init = (dest / "src" / "my_app" / "__init__.py").read_text()
    assert "{{" not in init
    assert 'name = "my-app"' in (dest / "pyproject.toml").read_text()
    assert 'app = "my_app:main"' in (dest / "pyproject.toml").read_text()

    # the generated project is understood by `dev` / `build`
    project = load_project(dest)
    assert project.app == "my_app:main"
    assert project.tauri_dir == (dest / "src" / "my_app").resolve()
    assert project.frontend_dir == dest.resolve()
    assert project.dev_url == "http://localhost:1420"

    with pytest.raises(CliError):
        new("my-app", dest)  # not empty
    with pytest.raises(CliError):
        new("My_App", tmp_path / "bad")
