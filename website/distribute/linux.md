# Linux

```bash
uv run pytauri-next build                 # .deb + AppImage (+ .rpm with rpmbuild)
uv run pytauri-next build -b deb          # .deb only
uv run pytauri-next build -b appimage     # AppImage only
uv run pytauri-next build -b rpm          # .rpm only
```

Requirements: Linux and [uv](https://docs.astral.sh/uv/). `appimagetool` is downloaded
on first use (into `~/.cache/pytauri-next/`). Build on the oldest distribution you want
to support: `pytauri-next-wheel` needs glibc 2.35 (Ubuntu 22.04, Debian 12, Fedora 36)
or newer.

## Output

```text
target/bundle/
├── deb/my-app_0.1.0_amd64.deb
├── rpm/my-app-0.1.0-1.x86_64.rpm
└── appimage/my-app_0.1.0_x86_64.AppImage
```

[Sidecars](index.md#sidecars) are installed next to the app executable, in `libexec/`
(`/usr/lib/<slug>/libexec/` in the `.deb` and `.rpm`).

File names use a lowercase slug of `productName`; the architecture is the build
machine's (`amd64`/`x86_64` or `arm64`/`aarch64`).

## `.deb`

Installs:

| Path | What |
|---|---|
| `/usr/lib/my-app/` | the embedded Python, your app and its dependencies |
| `/usr/bin/my-app` | the launcher |
| `/usr/share/applications/my-app.desktop` | the menu entry |
| `/usr/share/icons/hicolor/512x512/apps/my-app.png` | the icon (largest `.png` of `bundle.icon`) |

It depends on the system webview, installed automatically by `apt`:
`libwebkit2gtk-4.1-0` and `libgtk-3-0`.

```bash
sudo apt install ./my-app_0.1.0_amd64.deb
```

## `.rpm`

Made when `rpmbuild` is installed (`sudo apt install rpm`, `sudo dnf install rpm-build`):
the same files as the `.deb`, for Fedora, RHEL, openSUSE... It requires `webkit2gtk4.1`
and `gtk3`, installed by `dnf`:

```bash
sudo dnf install ./my-app-0.1.0-1.x86_64.rpm
```

## AppImage

One portable file: make it executable and run it.

```bash
chmod +x my-app_0.1.0_x86_64.AppImage
./my-app_0.1.0_x86_64.AppImage
```

It embeds Python and your app, and uses the system WebKitGTK (`libwebkit2gtk-4.1-0`,
present on most desktops). Running an AppImage needs FUSE 2 (`libfuse2`); without it,
set `APPIMAGE_EXTRACT_AND_RUN=1`.

## Configuration

From `app.toml`:

| Key | Used for |
|---|---|
| `productName` | menu entry name, file names (as a lowercase slug) |
| `version` | package version |
| `shortDescription` | `.deb` description |
| `bundle.icon` | the largest `.png` becomes the icon |

