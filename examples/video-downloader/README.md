<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Video Downloader

📖 Documentation: <https://pytauri-next.vercel.app/>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a video browser with a
download button, written in Python + React and packaged as a standalone app with **no
Rust toolchain**. Search and downloads are done by the [yt-dlp](https://github.com/yt-dlp/yt-dlp)
Python library.

- **Home**: topics and search (or paste a link), a grid of videos with a download button;
  a download fills a bar along the video's thumbnail
- **Watch**: an in-app player, the description, *Up next*, and a **Download** menu by
  quality (best, 2160p to 360p, audio only)
- **Downloads**: progress, cancel, *Show in folder*; files go to the Downloads folder
- **Updates**: installed apps update themselves from the GitHub releases

Only download videos you have the right to download.

[Download the latest release](https://github.com/tsiresymila1/pytauri/releases/latest)
(macOS Apple Silicon `.dmg`, Linux `.AppImage`, Windows `-setup.exe`).

## How it is built

| Python command (`src-python/video_downloader/__init__.py`) | What it does |
|---|---|
| `search` | the first videos for a query (`ytsearch24:`) |
| `video` | details, the qualities to download, and a stream to watch in the app |
| `download` | downloads at a quality; progress goes to the UI through a `Channel` |
| `cancel` | stops a download; its partial file is removed |
| `reveal` | shows a downloaded file in Finder / Explorer |

yt-dlp blocks while it works, so every call runs in a worker thread
(`anyio.to_thread.run_sync`): searches and downloads run side by side, and the UI stays
responsive. A download checks for cancellation on each progress update, so closing the
app stops it cleanly too.

## Run

```bash
npm install
uv sync
uv run pytauri-next dev      # hot reload of the Python commands and the React UI
```

## Package

```bash
uv run pytauri-next build    # target/bundle/: .app and .dmg, .AppImage, -setup.exe
```

Optional tools, found in `PATH` (and in `/opt/homebrew/bin`, `/usr/local/bin` when the
app is started from Finder):

- `ffmpeg`: HD downloads (merges the video and audio streams); without it, the best file
  that already contains video and audio is downloaded
- `deno` or `node`: needed by yt-dlp for YouTube

## Release

```bash
git tag demo/video-downloader/v0.2.0 && git push fork demo/video-downloader/v0.2.0
# CI (demo-release.yml) builds Linux and Windows and publishes the release; then, on a Mac:
scripts/demo-release-macos.sh demo/video-downloader/v0.2.0
```

The tag's version must be `version` in `app.toml` and `pyproject.toml`.
