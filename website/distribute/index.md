# Distribute

```bash
uv run pytauri-next build
```

builds everything your users need, for the OS it runs on:

1. runs `beforeBuildCommand`, which builds the frontend into `src-python/<package>/frontend/`;
2. builds the Python wheel and sdist into `target/wheels/`;
3. makes the installable app, with an embedded Python, into `target/bundle/`.

| OS | Bundles (`-b/--bundles`) | Your users get | Details |
|---|---|---|---|
| macOS | `app`, `dmg` | `My App.app` in a drag-and-drop `.dmg` | [macOS](macos.md) |
| Linux | `deb`, `appimage`, `rpm` | `.deb` and `.rpm` packages, a portable `.AppImage` | [Linux](linux.md) |
| Windows | `app`, `nsis`, `msi` | `My App.exe`, its `setup.exe` installer and an `.msi` | [Windows](windows.md) |

For Android (AAB, APK), use `pytauri-next android build`: see [Share and Publish](../guide/android-publish.md).

Your users need **nothing else**: no Python, no Node.js. Nothing is compiled on your
side either: no Rust, no C compiler.

Each OS builds its own bundles: build the Windows installer on Windows, the `.deb` on
Linux... A CI with one runner per OS does all of them (see below).

```bash
uv run pytauri-next build -b deb          # only some bundles
uv run pytauri-next build --no-bundle     # only the wheel and sdist
uv run pytauri-next bundle                # bundles from the last built wheel
```

## Size

The embedded Python is trimmed: bytecode only (no `.py` sources), standard library
zipped, test suites, `pip` and `tkinter` removed, binaries stripped. Every package of
`[project.dependencies]` is added: keep them lean. A new project:

| | To download | Installed |
|---|---|---|
| macOS | 19 MB (`.dmg`) | 49 MB |
| Linux | about 21 MB (`.deb`, `.rpm`, AppImage) | |
| Windows | 19 MB (`.msi`), 24 MB (`.exe`) | |
| Android | about 21 MB for each processor | |

## Python packages

The wheel in `target/wheels/` is a normal Python package too: `pytauri-next-wheel` is a
dependency and brings the platform binary. Publish it with `uv publish`; your users
then run:

```bash
uvx my-app            # or: pipx install my-app
```

The `[project.gui-scripts]` entry of `pyproject.toml` creates the `my-app` launcher
(without a console window on Windows).

## Build on every OS with GitHub Actions

```yaml [.github/workflows/release.yml]
on: { push: { tags: ["v*"] } }
jobs:
  build:
    strategy:
      matrix:
        os: [macos-latest, ubuntu-22.04, windows-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - uses: actions/setup-node@v4
        with: { node-version: 22 }
      - if: runner.os == 'Linux'
        run: sudo apt-get update && sudo apt-get install -y libwebkit2gtk-4.1-0 libgtk-3-0
      - run: npm install && uv sync && uv run pytauri-next build
      - uses: actions/upload-artifact@v4
        with:
          name: bundles-${{ matrix.os }}
          path: target/bundle/
```

NSIS is preinstalled on GitHub's Windows runners.

## Sidecars

Ship a binary your app runs (a compiled Node.js script, `ffmpeg`...) the way Tauri does,
with `bundle.externalBin` in `app.toml`:

```toml
[bundle]
externalBin = ["binaries/node", "binaries/ffmpeg"]
```

Each entry needs one file per platform, named with the Rust target triple (`rustc -Vv`,
`host:`), next to `app.toml`:

```text
binaries/node-aarch64-apple-darwin
binaries/node-x86_64-pc-windows-msvc.exe
binaries/node-x86_64-unknown-linux-gnu
```

`bundle` copies it next to the app's executable without the triple (`node`, `node.exe`)
and signs it (macOS, Windows). It is not stripped or modified. A missing file stops the
build and names the file to add. `pytauri-next dev` links the same files, so the code is
the same in dev and in a bundle. On macOS a sidecar must be a Mach-O binary (not a
script): turn a Node script into one with `bun build --compile` or `@yao-pkg/pkg`.

From Python:

```python
import subprocess

from pytauri_wheel import sidecar_path

subprocess.run([sidecar_path("binaries/ffmpeg"), "-i", src, dst], check=True)
```

From the frontend, enable the shell plugin (`[plugins.shell]` in `app.toml`) and allow the
sidecar in a capability, like in Tauri: nothing is allowed by default, and `args` lists
what it may receive (`true` for anything, or fixed values and `{ validator = "regex" }`).
Keep scoped permissions in a `.json` capability (`pytauri-next capability grant/revoke`
keep them intact):

```json title="capabilities/sidecar.json"
{
  "identifier": "sidecar",
  "windows": ["main"],
  "permissions": [
    {
      "identifier": "shell:allow-execute",
      "allow": [{ "name": "binaries/node", "sidecar": true, "args": ["script.js", { "validator": "\\S+" }] }]
    }
  ]
}
```

```ts
import { Command } from "pytauri-next/shell";

const out = await Command.sidecar("binaries/node", ["script.js", "x"]).execute();
```

Use `shell:allow-spawn` the same way for `spawn()` (long-running sidecars, streamed output).

Under `dev`, the sidecar sits next to the dev executable (the dev `.app` on macOS, the
venv's `python` elsewhere): `sidecar_path()` always finds it, and `Command.sidecar` does
where the process reports that folder as its executable's.

## App icon

Generate every icon from one square image (1024x1024 PNG recommended):

```bash
uv run pytauri-next icon my-logo.png
```

It writes `icons/` next to `app.toml`: PNG sizes, `icon.ico` (Windows) and `icon.icns`
(macOS). `bundle.icon` in `app.toml` lists the icons used by the bundles.

