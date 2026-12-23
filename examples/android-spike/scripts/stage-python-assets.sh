#!/bin/sh
# Pack a prepared Python root into one stored zip under the Android assets dir, so Gradle packs it into the APK.
# One file, not a tree: aapt drops `_*` directories (e.g. zipfile/_path) from loose assets.
# The Rust side extracts it to the app files dir on first launch (see src-tauri/src/lib.rs).
# usage: stage-python-assets.sh <python-root>
#   <python-root>: dir with lib/python3.14/ (stdlib + site-packages), e.g. the spike's pyroot.
#   libpython*.so is skipped: it ships as a native lib (jniLibs), not as an asset.
set -e
SRC="$1"
[ -d "$SRC/lib/python3.14" ] || { echo "not a python root: $SRC" >&2; exit 1; }
DEST="$(cd "$(dirname "$0")/.." && pwd)/src-tauri/gen/android/app/src/main/assets"
rm -rf "$DEST/python" "$DEST/python.zip"
mkdir -p "$DEST"
(cd "$SRC" && zip -qr0 "$DEST/python.zip" . -x '*__pycache__*' '*libpython*.so')
echo "staged $(du -h "$DEST/python.zip" | cut -f1) into $DEST/python.zip"
