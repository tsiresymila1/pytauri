"""Capabilities: which windows get which permissions.

A capability is a file in `<tauri_dir>/capabilities/` (TOML or JSON), with an `identifier`,
the `windows` it applies to, and its `permissions`. Permissions are `"core:default"`,
`"<plugin>:<permission>"`, or `"<plugin>:default"` for a plugin's defaults.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # pyright: ignore[reportMissingImports]

__all__ = [
    "Capability",
    "CapabilityError",
    "grant",
    "list_capabilities",
    "new_capability",
    "revoke",
]

_IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9_-]*")
_PERMISSION = re.compile(r"[a-z0-9][a-z0-9_-]*(:[a-z0-9][a-z0-9_-]*)?")


class CapabilityError(Exception):
    """A capability could not be read or changed; the message says why."""


@dataclass
class Capability:
    """One capability file of the project."""

    path: Path
    identifier: str
    windows: list[str] = field(default_factory=lambda: list[str]())
    permissions: list[str] = field(default_factory=lambda: list[str]())


def _dir(tauri_dir: Path) -> Path:
    return tauri_dir / "capabilities"


def _read(path: Path) -> dict[str, Any]:
    text = path.read_text("utf-8")
    try:
        if path.suffix == ".json":
            return json.loads(text)  # pyright: ignore[reportAny]
        return tomllib.loads(text)
    except (ValueError, tomllib.TOMLDecodeError) as e:
        raise CapabilityError(f"{path.name}: {e}") from e


def _identifier(permission: Any) -> str:
    """A permission is `"plugin:name"` or `{identifier = ..., allow = [...]}` (a scope)."""
    if isinstance(permission, dict):
        return str(permission.get("identifier"))  # pyright: ignore[reportUnknownMemberType]
    return str(permission)


def _raw_permissions(cap: Capability) -> list[Any]:
    """The permissions as written, scopes included (`Capability.permissions` has names)."""
    return list(_read(cap.path).get("permissions", []))


def _capability(path: Path) -> Capability:
    data = _read(path)
    identifier = data.get("identifier")
    if not isinstance(identifier, str):
        raise CapabilityError(f"{path.name}: `identifier` must be a string")
    windows = data.get("windows", [])
    permissions = data.get("permissions", [])
    if not isinstance(windows, list) or not isinstance(permissions, list):
        raise CapabilityError(f"{path.name}: `windows` and `permissions` must be lists")
    return Capability(
        path=path,
        identifier=identifier,
        windows=[str(w) for w in windows],  # pyright: ignore[reportUnknownVariableType]
        permissions=[_identifier(p) for p in permissions],  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
    )


def list_capabilities(tauri_dir: Path) -> list[Capability]:
    """Every capability file under `<tauri_dir>/capabilities/`, sorted by name."""
    folder = _dir(tauri_dir)
    if not folder.is_dir():
        return []
    files = sorted([*folder.glob("*.toml"), *folder.glob("*.json")])
    return [_capability(path) for path in files]


def _find(tauri_dir: Path, identifier: str) -> Capability:
    for cap in list_capabilities(tauri_dir):
        if cap.identifier == identifier:
            return cap
    raise CapabilityError(f"no capability `{identifier}` in {_dir(tauri_dir)}")


def _check_permission(permission: str) -> None:
    if not _PERMISSION.fullmatch(permission):
        raise CapabilityError(
            f"invalid permission `{permission}`: expected `plugin:permission`"
        )


def new_capability(
    tauri_dir: Path,
    identifier: str,
    *,
    windows: list[str],
    permissions: list[str],
    description: str = "",
    force: bool = False,
) -> Path:
    """Write `<identifier>.toml` in the capabilities folder; returns its path."""
    if not _IDENTIFIER.fullmatch(identifier):
        raise CapabilityError(
            f"invalid identifier `{identifier}`: use lowercase letters, digits, `-` and `_`"
        )
    if not windows:
        raise CapabilityError(
            "a capability applies to at least one window (`--window`)"
        )
    for permission in permissions:
        _check_permission(permission)
    path = _dir(tauri_dir) / f"{identifier}.toml"
    if path.exists() and not force:
        raise CapabilityError(f"{path.name} exists (use --force to overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f'identifier = "{identifier}"']
    if description:
        lines.append(f"description = {json.dumps(description)}")
    lines.append(f"windows = {json.dumps(windows)}")
    lines.append(f"permissions = {json.dumps(permissions)}")
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return path


def _write(cap: Capability, permissions: list[Any]) -> None:
    if cap.path.suffix != ".json" and any(isinstance(p, dict) for p in permissions):
        raise CapabilityError(
            f"{cap.path.name} has permissions with a scope: edit it by hand, "
            "or keep scoped permissions in a .json capability"
        )
    if cap.path.suffix == ".json":
        data = _read(cap.path)
        data["permissions"] = permissions
        cap.path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
        return
    text = cap.path.read_text("utf-8")
    replaced, count = re.subn(
        r"^permissions\s*=.*$",
        "permissions = " + json.dumps(permissions),
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count == 0:
        replaced = text.rstrip("\n") + f"\npermissions = {json.dumps(permissions)}\n"
    cap.path.write_text(replaced, "utf-8")


def grant(tauri_dir: Path, identifier: str, permission: str) -> bool:
    """Add `permission` to a capability. Returns False if it was already granted."""
    _check_permission(permission)
    cap = _find(tauri_dir, identifier)
    if permission in cap.permissions:
        return False
    _write(cap, [*_raw_permissions(cap), permission])
    return True


def revoke(tauri_dir: Path, identifier: str, permission: str) -> bool:
    """Remove `permission` from a capability. Returns False if it was not granted."""
    cap = _find(tauri_dir, identifier)
    if permission not in cap.permissions:
        return False
    _write(cap, [p for p in _raw_permissions(cap) if _identifier(p) != permission])
    return True
