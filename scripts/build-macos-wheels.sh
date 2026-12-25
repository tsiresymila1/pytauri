#!/usr/bin/env bash
# Build the macOS wheels of pytauri-next-wheel locally and upload them to PyPI.
#
# GitHub's macOS runners rarely start for this repo, so the release workflow builds
# Linux and Windows only, and macOS wheels are built here, on a Mac:
#
#   scripts/build-macos-wheels.sh            # build into target/macos-wheels/
#   scripts/build-macos-wheels.sh --publish  # then upload (UV_PUBLISH_TOKEN)
#
# Wheels: arm64 and x86_64 (abi3, CPython >= 3.10) and arm64 free-threaded (cp314t),
# from an sdist of the checked-out version, for macOS 11+.
set -euo pipefail
[ "$(uname)" = Darwin ] || { echo "macOS only" >&2; exit 1; }
root="$(cd "$(dirname "$0")/.." && pwd)"
out="$root/target/macos-wheels"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
rm -rf "$out" && mkdir -p "$out"
rustup target add aarch64-apple-darwin x86_64-apple-darwin >/dev/null

cd "$root"
uv build --package pytauri-next-wheel --no-sources --sdist --out-dir "$work"
sdist="$(ls "$work"/*.tar.gz)"
export MACOSX_DEPLOYMENT_TARGET=11.0 CARGO_TARGET_DIR="$work/target"

build() {  # build PYTHON [CARGO_BUILD_TARGET]
  echo "== $1 ${2:-native}"
  # built outside the repository: inside it, cargo would take the root workspace
  (cd "$work" && CARGO_BUILD_TARGET="${2:-}" UV_PYTHON="$1" uv build --wheel --out-dir "$work/dist" "$sdist")
  rm -rf "$CARGO_TARGET_DIR"  # several GB for each
}
build cpython-3.12-macos-aarch64 aarch64-apple-darwin
build cpython-3.12-macos-aarch64 x86_64-apple-darwin
build cpython-3.14t-macos-aarch64 aarch64-apple-darwin

cp "$work"/dist/*.whl "$out"/

# the free-threaded wheel must keep the GIL off
for module in pytauri_wheel.ext_mod pytauri pytauri_wheel.lib; do
  uv run --isolated --no-project --python cpython-3.14t-macos-aarch64 \
    --with "$(ls "$out"/*cp314t*.whl)" python -X faulthandler -c \
    "import sys, $module; assert not sys._is_gil_enabled(), '$module re-enabled the GIL'"
done
ls -lh "$out"

if [ "${1:-}" = --publish ]; then
  uv publish "$out"/*.whl
fi
