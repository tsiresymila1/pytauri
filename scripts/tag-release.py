"""Tag a release: `python scripts/tag-release.py pytauri-next-cli [--push REMOTE]`.

Reads the package's version (python/*/pyproject.toml, crates/*/Cargo.toml or a
package.json), creates the tag the publish workflows run on
(`py/<package>/v<version>`, `rs/...`, `js/...`) and pushes it.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import tomllib

ROOT = Path(__file__).parent.parent


def find(package: str, kind: str = "") -> tuple[str, str]:
    """(kind, version) of `package` (the same name can be on PyPI and npm: `kind`)."""
    for path in ROOT.glob("python/*/pyproject.toml") if kind in ("", "py") else ():
        project = tomllib.loads(path.read_text("utf-8")).get("project", {})
        if project.get("name") == package:
            return "py", project["version"]
    for path in ROOT.glob("crates/*/Cargo.toml") if kind in ("", "rs") else ():
        crate = tomllib.loads(path.read_text("utf-8")).get("package", {})
        if crate.get("name") == package and isinstance(crate.get("version"), str):
            return "rs", crate["version"]
    js = [
        *ROOT.glob("crates/*/guest-js/package.json"),
        *ROOT.glob("packages/*/package.json"),
    ]
    for path in js if kind in ("", "js") else ():
        data = json.loads(path.read_text("utf-8"))
        if data.get("name") == package:
            return "js", data["version"]
    raise SystemExit(f"no package named {package!r}")


def main() -> int:
    """Tag the release of a package and push the tag."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", help="e.g. pytauri-next-cli, pytauri-next-wheel")
    parser.add_argument(
        "--push", default="origin", metavar="REMOTE", help="default: origin"
    )
    parser.add_argument(
        "--kind", choices=["py", "rs", "js"], default="", help="py, rs or js"
    )
    parser.add_argument("--dry-run", action="store_true", help="only print the tag")
    args = parser.parse_args()

    kind, version = find(args.package, args.kind)
    tag = f"{kind}/{args.package}/v{version}"
    print(tag)
    if args.dry_run:
        return 0
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    ).stdout
    if dirty.strip():
        print(
            "warning: uncommitted changes are not part of the release", file=sys.stderr
        )
    subprocess.run(["git", "tag", tag], check=True, cwd=ROOT)
    subprocess.run(["git", "push", args.push, tag], check=True, cwd=ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
