# Tutorial: from zero to a self-updating release

In this tutorial you build a small app, ship it for macOS, Linux and Windows from
GitHub, then publish a second version that installed copies pick up by themselves.

The finished result is the
[Video Downloader example](https://github.com/tsiresymila1/pytauri/tree/main/examples/video-downloader):
[download it](https://github.com/tsiresymila1/pytauri/releases/latest) to see where
you are going.

You need [uv](https://docs.astral.sh/uv/), Node.js and a GitHub repository. No Rust.

## 1. Create the app

```bash
uvx pytauri-next-cli new my-app -m npm -t react-ts -y
cd my-app
npm install
uv sync
uv run pytauri-next dev
```

A window opens. Keep it running: every save below reloads it.

## 2. Add a Python command

In `src-python/my_app/__init__.py`, next to `greet`:

```python
import platform

from pydantic import BaseModel


class SystemInfo(BaseModel):
    os: str
    python: str


@commands.command()
async def system_info() -> SystemInfo:
    return SystemInfo(os=platform.platform(), python=platform.python_version())
```

Saving regenerates the TypeScript client (`src/client/`), so the frontend calls it
with types:

```tsx title="src/App.tsx"
import { useEffect, useState } from "react";
import { pyInvoke } from "pytauri-next";

const [info, setInfo] = useState<{ os: string; python: string }>();
useEffect(() => {
  pyInvoke<{ os: string; python: string }>("system_info").then(setInfo);
}, []);
// ...
<p>{info && `${info.os}, Python ${info.python}`}</p>
```

More: [Commands](../develop/calling-python.md),
[Events & Channels](../develop/calling-frontend.md).

## 3. Make it update itself

```bash
uv run pytauri-next add updater     # check and install updates
uv run pytauri-next add process     # restart after the update
uv run pytauri-next signer generate # ~/.pytauri-next/my-app.key (+ .pub)
```

Point the app at your GitHub releases (replace `me/my-app`), with the public key
`signer generate` printed:

```toml title="src-python/my_app/app.toml"
[bundle]
createUpdaterArtifacts = true

[plugins.updater]
pubkey = "dW50cnVzdGVkIGNvbW1lbnQ6..."
endpoints = ["https://github.com/me/my-app/releases/latest/download/latest.json"]
```

```toml title="pyproject.toml"
[tool.pytauri-next]
updater-url = "https://github.com/me/my-app/releases/latest/download"
```

Then offer the update when the app starts:

```tsx title="src/App.tsx"
import { checkForUpdate, type AppUpdate } from "pytauri-next/updater";

const [update, setUpdate] = useState<AppUpdate | null>(null);
useEffect(() => {
  checkForUpdate().then(setUpdate); // null: up to date, offline or no release yet
}, []);
// ...
{update && (
  <button onClick={() => update.install()}>
    Update to {update.version} and restart
  </button>
)}
```

## 4. Release from GitHub

Store the secret key and its password as repository secrets (Settings → Secrets and
variables → Actions):

```bash
gh secret set SIGNING_KEY < ~/.pytauri-next/my-app.key
gh secret set SIGNING_KEY_PASSWORD   # type the password
```

```yaml title=".github/workflows/release.yml"
name: Release
on: { push: { tags: ["v*"] } }

jobs:
  bundle:
    strategy:
      matrix:
        include:
          - { os: macos-latest, bundles: "app,dmg" }
          - { os: ubuntu-22.04, bundles: appimage }
          - { os: windows-latest, bundles: nsis }
    runs-on: ${{ matrix.os }}
    env:
      PYTAURI_NEXT_SIGNING_PRIVATE_KEY: ${{ secrets.SIGNING_KEY }}
      PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD: ${{ secrets.SIGNING_KEY_PASSWORD }}
    defaults: { run: { shell: bash } }
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - uses: actions/setup-node@v4
        with: { node-version: 22 }
      - if: runner.os == 'Linux'
        run: sudo apt-get update && sudo apt-get install -y libwebkit2gtk-4.1-0 libgtk-3-0
      - run: npm ci && uv sync && uv run pytauri-next build -b "${{ matrix.bundles }}"
      - uses: actions/upload-artifact@v4
        with:
          name: bundle-${{ matrix.os }}
          path: |
            target/bundle/latest.json
            target/bundle/*/*.dmg
            target/bundle/*/*.tar.gz*
            target/bundle/*/*.AppImage*
            target/bundle/*/*-setup.exe*

  release:
    needs: bundle
    runs-on: ubuntu-latest
    permissions: { contents: write }
    steps:
      - uses: actions/download-artifact@v4
        with: { path: bundles }
      # one latest.json for every OS; GitHub turns spaces in file names into dots
      - run: |
          mkdir release
          python3 - <<'EOF'
          import json, pathlib, shutil, urllib.parse
          merged = {"platforms": {}}
          for manifest in pathlib.Path("bundles").glob("*/latest.json"):
              data = json.loads(manifest.read_text())
              for target, entry in data.pop("platforms").items():
                  base, name = entry["url"].rsplit("/", 1)
                  name = urllib.parse.unquote(name).replace(" ", ".")
                  entry["url"] = f"{base}/{urllib.parse.quote(name)}"
                  merged["platforms"][target] = entry
              merged |= data
          for f in pathlib.Path("bundles").rglob("*"):
              if f.is_file() and f.name != "latest.json":
                  shutil.copy(f, pathlib.Path("release", f.name.replace(" ", ".")))
          pathlib.Path("release/latest.json").write_text(json.dumps(merged))
          EOF
      - run: gh release create "$GITHUB_REF_NAME" release/* -R "$GITHUB_REPOSITORY" --latest --generate-notes
        env: { GH_TOKEN: "${{ github.token }}" }
```

Ship version 0.1.0 (the `version` of `app.toml`):

```bash
git add -A && git commit -m "my-app 0.1.0"
git tag v0.1.0 && git push --follow-tags
```

About ten minutes later the release page has the `.dmg`, the `.AppImage` and the
Windows `-setup.exe`. Install one.

## 5. Ship an update

Change something visible, set `version = "0.2.0"` in `app.toml`, then:

```bash
git commit -am "my-app 0.2.0"
git tag v0.2.0 && git push --follow-tags
```

Once the release is out, open the installed 0.1.0: it offers 0.2.0, installs it and
restarts on the new version.

## Next steps

- Sign the app so that macOS and Windows open it without warnings:
  [macOS](../distribute/macos.md), [Windows](../distribute/windows.md).
- Other packages (`.deb`, `.rpm`, `.msi`): [Distribute](../distribute/index.md).
- Store data: [Store](../develop/store.md), [SQL](../develop/sql.md).
