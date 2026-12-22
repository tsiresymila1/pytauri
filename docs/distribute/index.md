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
zipped, test suites, `pip` and `tkinter` removed, binaries stripped. A new project is
about **45 MB** installed (macOS `.dmg`: 16 MB). Every package of
`[project.dependencies]` is added: keep them lean.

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

```yaml title=".github/workflows/release.yml"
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

## App icon

Generate every icon from one square image (1024x1024 PNG recommended):

```bash
uv run pytauri-next icon my-logo.png
```

It writes `icons/` next to `app.toml`: PNG sizes, `icon.ico` (Windows) and `icon.icns`
(macOS). `bundle.icon` in `app.toml` lists the icons used by the bundles.
