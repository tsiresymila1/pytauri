"""Capabilities: create, grant and revoke permissions; completions list the commands."""

import json
from pathlib import Path

import pytest
from pytauri_next_cli import capabilities, cli


def test_new_then_grant_and_revoke(tmp_path: Path) -> None:
    capabilities.new_capability(
        tmp_path, "main-window", windows=["main"], permissions=["core:default"]
    )
    cap = capabilities.list_capabilities(tmp_path)[0]
    assert (cap.identifier, cap.windows, cap.permissions) == (
        "main-window",
        ["main"],
        ["core:default"],
    )

    assert capabilities.grant(tmp_path, "main-window", "dialog:default") is True
    assert capabilities.grant(tmp_path, "main-window", "dialog:default") is False
    perms = capabilities.list_capabilities(tmp_path)[0].permissions
    assert perms == ["core:default", "dialog:default"]

    assert capabilities.revoke(tmp_path, "main-window", "core:default") is True
    assert capabilities.list_capabilities(tmp_path)[0].permissions == ["dialog:default"]


def test_json_capability_keeps_its_shape(tmp_path: Path) -> None:
    folder = tmp_path / "capabilities"
    folder.mkdir()
    (folder / "extra.json").write_text(
        '{"identifier": "extra", "windows": ["main"], "permissions": []}', "utf-8"
    )
    assert capabilities.grant(tmp_path, "extra", "fs:default") is True
    assert capabilities.list_capabilities(tmp_path)[0].permissions == ["fs:default"]


def test_refuses_bad_input_and_overwrite(tmp_path: Path) -> None:
    with pytest.raises(capabilities.CapabilityError, match="invalid identifier"):
        capabilities.new_capability(
            tmp_path, "Bad Name", windows=["main"], permissions=[]
        )
    with pytest.raises(capabilities.CapabilityError, match="at least one window"):
        capabilities.new_capability(tmp_path, "x", windows=[], permissions=[])
    with pytest.raises(capabilities.CapabilityError, match="invalid permission"):
        capabilities.new_capability(
            tmp_path, "x", windows=["main"], permissions=["Dialog!"]
        )
    capabilities.new_capability(tmp_path, "x", windows=["main"], permissions=[])
    with pytest.raises(capabilities.CapabilityError, match="--force"):
        capabilities.new_capability(tmp_path, "x", windows=["main"], permissions=[])
    with pytest.raises(capabilities.CapabilityError, match="no capability"):
        capabilities.grant(tmp_path, "missing", "fs:default")


def test_completions_list_every_command_and_nested_ones() -> None:
    parser = cli.build_parser()
    names = set(cli._subcommands(parser))  # pyright: ignore[reportPrivateUsage]
    for shell in ("bash", "zsh", "fish"):
        script = cli.completion_script(parser, shell)
        for name in names:
            assert (
                f" {name}" in script or f"'{name}" in script or f"{name}:" in script
            ), (shell, name)
        assert "list new" in cli.completion_script(parser, "bash")  # capability
        assert "grant revoke" in cli.completion_script(parser, "bash")  # permission


def test_scoped_permissions_survive_grant_and_revoke(tmp_path: Path) -> None:
    scoped = {
        "identifier": "shell:allow-execute",
        "allow": [{"name": "binaries/node", "sidecar": True, "args": ["a.js"]}],
    }
    path = tmp_path / "capabilities" / "sidecar.json"
    path.parent.mkdir()
    path.write_text(
        json.dumps(
            {"identifier": "sidecar", "windows": ["main"], "permissions": [scoped]}
        ),
        "utf-8",
    )
    assert capabilities.list_capabilities(tmp_path)[0].permissions == [
        "shell:allow-execute"
    ]
    assert capabilities.grant(tmp_path, "sidecar", "dialog:default")
    assert json.loads(path.read_text("utf-8"))["permissions"] == [
        scoped,
        "dialog:default",
    ]
    assert capabilities.revoke(tmp_path, "sidecar", "shell:allow-execute")
    assert json.loads(path.read_text("utf-8"))["permissions"] == ["dialog:default"]
