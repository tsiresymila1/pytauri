#!/usr/bin/env bash
# Add the macOS (Apple Silicon) build of the Video Downloader to its GitHub release.
#
# GitHub's macOS runners rarely start for this repo: `demo-release.yml` builds Linux and
# Windows and publishes the release, then on a Mac:
#
#   scripts/demo-release-macos.sh demo/video-downloader/v0.2.0
#
# It builds the .app and .dmg, signs the update with the demo's key
# (~/.pytauri-next/video-downloader.key and .password, or the PYTAURI_NEXT_SIGNING_*
# variables), uploads them, and adds `darwin-aarch64` to the release's latest.json.
set -euo pipefail
tag="${1:?usage: scripts/demo-release-macos.sh demo/video-downloader/vX.Y.Z}"
version="${tag##*/v}"
repo="${REPO:-tsiresymila1/pytauri}"
root="$(cd "$(dirname "$0")/.." && pwd)"
app="$root/examples/video-downloader"

[ "$(uname -s)-$(uname -m)" = Darwin-arm64 ] || { echo "needs an Apple Silicon Mac" >&2; exit 1; }
grep -q "^version = \"$version\"" "$app/src-python/video_downloader/app.toml" ||
  { echo "app.toml version is not $version" >&2; exit 1; }
gh release view "$tag" -R "$repo" >/dev/null ||
  { echo "no release $tag yet: wait for demo-release.yml" >&2; exit 1; }

export PYTAURI_NEXT_SIGNING_PRIVATE_KEY="${PYTAURI_NEXT_SIGNING_PRIVATE_KEY:-$HOME/.pytauri-next/video-downloader.key}"
if [ -z "${PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD:-}" ]; then
  PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD="$(cat "$HOME/.pytauri-next/video-downloader.password")"
  export PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD
fi
# release notes: the version's section of examples/video-downloader/CHANGELOG.md

cd "$app"
npm ci
uv sync
uv run pytauri-next build -b app,dmg

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
gh release download "$tag" -R "$repo" -p latest.json -D "$work"
# name the files as the release job does, and add this build to latest.json
python3 - "$app/target/bundle" "$work" <<'EOF'
import json, pathlib, shutil, sys, urllib.parse

bundle, work = map(pathlib.Path, sys.argv[1:])
target = "darwin-aarch64"


def asset(name: str) -> str:
    """GitHub turns spaces into dots; macOS files get their arch."""
    name = name.replace(" ", ".")
    for ext in (".app.tar.gz.sig", ".app.tar.gz", ".dmg"):
        if name.endswith(ext):
            return f"{name[: -len(ext)]}_aarch64{ext}"
    return name


(entry,) = json.loads((bundle / "latest.json").read_text())["platforms"].values()
base, name = entry["url"].rsplit("/", 1)
entry["url"] = f"{base}/{urllib.parse.quote(asset(urllib.parse.unquote(name)))}"
manifest = work / "latest.json"
merged = json.loads(manifest.read_text())
merged["platforms"][target] = entry
manifest.write_text(json.dumps(merged, indent=2))
out = work / "assets"
out.mkdir()
version = merged["version"]  # older .dmg files may still be in target/bundle
for f in [*bundle.glob(f"macos/*_{version}.dmg"), *bundle.glob("macos/*.app.tar.gz*")]:
    shutil.copy(f, out / asset(f.name))
shutil.copy(manifest, out / "latest.json")
print(json.dumps(merged, indent=2))
EOF
gh release upload "$tag" -R "$repo" --clobber "$work"/assets/*
echo "added macOS to $tag"
