#!/usr/bin/env bash
# Build the VitePress docs (website/) and deploy them to Vercel (project `pytauri-next`).
# Usage: scripts/deploy-docs.sh [--prod]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root/website"
[ -d node_modules ] || npm ci
npm run api      # Python API reference, from the sources (griffe)
npm run build
# ponytail: the output directory name is the Vercel project name
out="$root/website/.vitepress/pytauri-next"
rm -rf "$out" && cp -R .vitepress/dist "$out"
cd "$out" && vercel deploy --yes "$@"
