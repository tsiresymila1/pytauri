#!/bin/sh
# Copy a prepared Python root into the Android assets dir, so Gradle packs it into the APK.
# The Rust side extracts it to the app files dir on first launch (see src-tauri/src/lib.rs).
# usage: stage-python-assets.sh <python-root>
#   <python-root>: dir with lib/python3.14/ (stdlib + site-packages), e.g. the spike's pyroot.
#   libpython*.so is skipped: it ships as a native lib (jniLibs), not as an asset.
set -e
SRC="$1"
[ -d "$SRC/lib/python3.14" ] || { echo "not a python root: $SRC" >&2; exit 1; }
DEST="$(cd "$(dirname "$0")/.." && pwd)/src-tauri/gen/android/app/src/main/assets/python"
rm -rf "$DEST"
mkdir -p "$DEST"
(cd "$SRC" && tar -cf - --exclude='__pycache__' --exclude='libpython*.so' .) | (cd "$DEST" && tar -xf -)
echo "staged $(find "$DEST" -type f | wc -l | tr -d ' ') files into $DEST"
