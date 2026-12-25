#!/usr/bin/env python3
"""Build the iOS wheels of `pytauri-next-wheel`, the only step that needs Rust. On a Mac.

    python scripts/ios/build_host.py [--target aarch64-apple-ios-sim] [--target aarch64-apple-ios]

into `target/ios-wheels/`. They hold what an app without Rust is made of:

- the Python side of `pytauri_wheel`, like the wheels of the other systems;
- `PytauriHost` (`crates/ios-host`): Tauri, the plugins, `pytauri_wheel.ext_mod`, and the Swift
  side of Tauri, in one dynamic library;
- `crates/ios-host/swift`, compiled with each app by Xcode.

`pytauri-next ios` installs one in the app, then only runs Xcode. It uses the wheels built
here, and not those of PyPI, when `PYTAURI_NEXT_SRC` is this directory.

Needs Xcode, uv, and Rust with the targets
(`rustup target add aarch64-apple-ios aarch64-apple-ios-sim`).
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT / "python" / "pytauri-next-cli" / "src"),
    str(ROOT / "scripts"),
]

from phone_wheel import python_files, write_wheel  # noqa: E402
from pytauri_next_cli import _ios_python  # noqa: E402

HOST = ROOT / "crates" / "ios-host"
OUT = ROOT / "target" / "ios-wheels"
PREFIX = "pytauri_wheel/_ios"


def compile_host(target: _ios_python.Slice) -> bytes:
    """Build the dynamic library; it finds `Python.framework` in the app."""
    python = _ios_python.python_framework() / target.directory
    env = {
        **os.environ,
        "RUSTFLAGS": f"-L native={python / 'lib'}",
        "PYO3_CROSS_LIB_DIR": str(python / "lib-arm64"),
        "PYO3_CROSS_PYTHON_VERSION": "3.14",
        "IPHONEOS_DEPLOYMENT_TARGET": _ios_python.MIN_VERSION,
        "CARGO_TARGET_DIR": str(HOST / "target"),
    }
    env.pop("SDKROOT", None)
    cargo = ["cargo", "build", "--locked", "--release", "--target", target.target]
    subprocess.run(cargo, cwd=HOST, env=env, check=True)
    built = HOST / "target" / target.target / "release" / "libpytauri_host.dylib"
    return built.read_bytes()


def main() -> None:
    """Build a wheel for each target."""
    slices = {s.target: s for s in _ios_python.SLICES.values()}
    parser = argparse.ArgumentParser(description="Build the iOS wheels")
    parser.add_argument("--target", action="append", choices=sorted(slices))
    parser.add_argument(
        "--clean", action="store_true", help="remove the 3 GB of each build after it"
    )
    parser.add_argument(
        "--host", type=Path, help="a library built before: only make the wheel"
    )
    args = parser.parse_args()
    python, version = python_files()
    for name in args.target or sorted(slices):
        target = slices[name]
        library = args.host.read_bytes() if args.host else compile_host(target)
        if args.clean:
            shutil.rmtree(HOST / "target", ignore_errors=True)
        host = {
            "PytauriHost": library,
            "PytauriHost.h": (HOST / "include" / "PytauriHost.h").read_bytes(),
            **{
                f"swift/{p.name}": p.read_bytes()
                for p in sorted((HOST / "swift").glob("*.swift"))
            },
        }
        files = python | {f"{PREFIX}/{name}": data for name, data in host.items()}
        wheel = write_wheel(OUT, target.tag, files, version)
        print(f"{wheel} ({wheel.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
