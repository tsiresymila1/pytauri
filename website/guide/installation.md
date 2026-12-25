# Installation

You need **Python**, **Node.js** (for the frontend) and **uv** (recommended). With
`pytauri-next-wheel` you do **not** need Rust.

## Python

Python **3.10 or newer**. Get it from <https://www.python.org/downloads/> or let `uv`
install it for you.

## uv

[uv](https://docs.astral.sh/uv/) manages the virtual environment, and `pytauri-next build`
uses it to fetch the relocatable Python embedded in your app.

:::tabs
== macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```
== Windows

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
:::

`pip` works too: replace `uv sync` with `pip install -e . pytauri-next-cli` and drop the
`uv run` prefix.

## Node.js

The frontend is a [Vite](https://vite.dev) project: install [Node.js](https://nodejs.org)
LTS, which ships `npm`. `pnpm`, `yarn` and `bun` work as well: `pytauri-next new` asks
which one to use and writes the matching commands in `app.toml`.

## System webview

:::tabs
== Windows

WebView2 is preinstalled on Windows 10 (since April 2018) and Windows 11. Otherwise,
install the "Evergreen Bootstrapper" from the
[WebView2 Runtime download section](https://developer.microsoft.com/en-us/microsoft-edge/webview2/#download-section).
== macOS

Nothing to install: WKWebView is part of macOS (11 or newer).
== Linux

Install WebKitGTK and its friends, e.g. on Debian / Ubuntu:

```bash
sudo apt install libwebkit2gtk-4.1-0 libgtk-3-0 libayatana-appindicator3-1
```

On Fedora: `sudo dnf install webkit2gtk4.1 gtk3 libappindicator-gtk3`; on Arch:
`sudo pacman -S webkit2gtk-4.1 gtk3 libappindicator-gtk3`.
:::

## Supported platforms

`pytauri-next-wheel` ships precompiled **abi3** wheels (one per platform, for every
Python >= 3.10):

| OS | Architectures |
|---|---|
| Windows | x64, arm64 |
| macOS | Intel, Apple Silicon |
| Linux (manylinux_2_35) | x64, arm64 |

On other platforms, `pip` builds the wheel from source, which needs the
[Rust prerequisites](../advanced/rust/index.md).

Android 7 and later is experimental, and needs more tools: see [Install the Android Tools](android-install.md).

## To build installers

`pytauri-next build` makes the installers of the OS it runs on:

- **macOS**: nothing more (`hdiutil`, `codesign` and `sips` come with macOS).
- **Linux**: nothing more; `appimagetool` is downloaded on first use.
- **Windows**: [NSIS](https://nsis.sourceforge.io/Download) for the installer
  (`winget install NSIS.NSIS`); `rcedit`, which sets the `.exe` icon, is downloaded on
  first use.

