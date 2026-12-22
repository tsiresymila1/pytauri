#!/usr/bin/env bash
# Build the docs and deploy them to Vercel (project `pytauri-next`).
# Usage: scripts/deploy-docs.sh [--prod]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
# ponytail: the output directory name is the Vercel project name
out="$root/site/pytauri-next"
rm -rf "$out"
(cd "$root" && uv run --no-sync mkdocs build -q -d "$out")
cd "$out" && vercel deploy --yes "$@"
