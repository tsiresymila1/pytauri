# Video Downloader

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a desktop app written in
Python + React, packaged as a standalone `.app` / `.dmg` with **no Rust toolchain**.
Downloads are done by the [yt-dlp](https://github.com/yt-dlp/yt-dlp) Python library.

- `info` / `download` / `reveal` are Python commands (`src-python/video_downloader/__init__.py`)
- download progress is streamed to the frontend through a `Channel`
- files go to the user's Downloads folder

Only download videos you have the right to download.

## Run

```bash
npm install
uv sync
uv run pytauri-next dev      # hot reload of the Python commands and the React UI
```

## Package

```bash
uv run pytauri-next build    # target/bundle/macos/Video Downloader.app + .dmg
```

Optional tools, found in `PATH` (and in `/opt/homebrew/bin`, `/usr/local/bin` when the
app is started from Finder):

- `ffmpeg`: best quality (merges the HD video and audio streams); without it, the best
  file that already contains video and audio is downloaded
- `deno` or `node`: needed by yt-dlp to download from YouTube
