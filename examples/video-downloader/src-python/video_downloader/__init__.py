"""Video Downloader: a pytauri-next example app built on yt-dlp.

- `info`: video metadata (title, thumbnail, duration...) for a URL
- `download`: downloads into the user's Downloads folder, streaming progress
  to the frontend through a channel
- `reveal`: shows a downloaded file in the file manager
"""

import os
import shutil
import sys
from pathlib import Path
from typing import Any, Literal, Optional, cast

import yt_dlp
from anyio import run_process, to_thread
from anyio.from_thread import start_blocking_portal
from pydantic import BaseModel
from pytauri import AppHandle, Commands, Manager
from pytauri.ipc import InvokeException, JavaScriptChannelId
from pytauri.webview import WebviewWindow
from pytauri_wheel.lib import builder_factory, context_factory
from yt_dlp.utils import DownloadError

# the directory of `Tauri.toml`, `capabilities/`, `icons/` and the built `frontend/`
SRC_TAURI_DIR = Path(__file__).parent.absolute()

# Apps started from Finder/Explorer get a minimal PATH: also look where package
# managers install deno/node (YouTube's JS challenges) and ffmpeg (HD merging).
_EXTRA_PATHS = [
    "/opt/homebrew/bin",
    "/usr/local/bin",
    str(Path.home() / ".deno" / "bin"),
    str(Path.home() / ".local" / "bin"),
]
os.environ["PATH"] = os.pathsep.join(
    [os.environ.get("PATH", ""), *(p for p in _EXTRA_PATHS if Path(p).is_dir())]
)

commands = Commands()


Browser = Literal["chrome", "firefox", "safari", "edge", "brave", "chromium"]


def _base_options(browser: Optional[Browser] = None) -> dict[str, Any]:
    options: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        # solve YouTube's JS challenges with whichever runtime is installed
        "js_runtimes": {"deno": {}, "node": {}},
    }
    if browser is not None:
        # sites asking to sign in (e.g. YouTube's "confirm you're not a bot"):
        # reuse the session of a browser where the user is signed in
        options["cookiesfrombrowser"] = (browser,)
    return options


def _ydl(options: dict[str, Any]) -> yt_dlp.YoutubeDL:
    return yt_dlp.YoutubeDL(cast(Any, options))


def _extract(ydl: yt_dlp.YoutubeDL, url: str, *, download: bool) -> dict[str, Any]:
    return dict(ydl.extract_info(url, download=download))


def _error(e: Exception) -> InvokeException:
    message = str(e).removeprefix("ERROR: ")
    return InvokeException(message)


# --- capabilities --------------------------------------------------------------


class Tools(BaseModel):
    ffmpeg: bool
    """Best quality needs ffmpeg to merge the video and audio streams."""
    js: bool
    """YouTube needs a JavaScript runtime (deno or node)."""


@commands.command()
async def tools() -> Tools:
    return Tools(
        ffmpeg=shutil.which("ffmpeg") is not None,
        js=shutil.which("deno") is not None or shutil.which("node") is not None,
    )


# --- info ----------------------------------------------------------------------


class Url(BaseModel):
    url: str
    browser: Optional[Browser] = None
    """Use the cookies of this browser."""


class VideoInfo(BaseModel):
    title: str
    uploader: Optional[str]
    duration: Optional[float]
    thumbnail: Optional[str]
    site: str


@commands.command()
async def info(body: Url) -> VideoInfo:
    def extract() -> dict[str, Any]:
        with _ydl(_base_options(body.browser)) as ydl:
            return _extract(ydl, body.url, download=False)

    try:
        data = await to_thread.run_sync(extract)
    except DownloadError as e:
        raise _error(e) from e
    return VideoInfo(
        title=data.get("title") or body.url,
        uploader=data.get("uploader"),
        duration=data.get("duration"),
        thumbnail=data.get("thumbnail"),
        site=data.get("extractor_key") or "",
    )


# --- download ------------------------------------------------------------------


class Progress(BaseModel):
    status: Literal["downloading", "processing", "finished"]
    percent: float
    speed: Optional[float]
    """Bytes per second."""
    eta: Optional[int]
    """Seconds."""


class DownloadRequest(Url):
    mode: Literal["video", "audio"]
    channel: JavaScriptChannelId[Progress]


@commands.command()
async def download(
    body: DownloadRequest, app_handle: AppHandle, webview_window: WebviewWindow
) -> str:
    """Download into the Downloads folder; returns the path of the file."""
    channel = body.channel.channel_on(webview_window.as_ref_webview())
    out_dir = Manager.path(app_handle).download_dir()

    def hook(d: dict[str, Any]) -> None:
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            eta = d.get("eta")  # an estimate: sometimes a float
            channel.send_model(
                Progress(
                    status="downloading",
                    percent=100 * done / total if total else 0,
                    speed=d.get("speed"),
                    eta=None if eta is None else round(eta),
                )
            )
        elif d["status"] == "finished":
            # a stream is done; merging/converting may follow
            channel.send_model(
                Progress(status="processing", percent=100, speed=None, eta=None)
            )

    options = _base_options(body.browser) | {
        "outtmpl": str(out_dir / "%(title)s [%(id)s].%(ext)s"),
        "progress_hooks": [hook],
    }
    if body.mode == "audio":
        options["format"] = "bestaudio[ext=m4a]/bestaudio"
    elif shutil.which("ffmpeg"):
        # H.264 + AAC first: VP9/Opus in an .mp4 show no picture in QuickTime and
        # many players. YouTube has H.264 up to 1080p; higher resolutions stay VP9.
        options |= {
            "format": "bv*[vcodec^=avc1]+ba[acodec^=mp4a]/bv*+ba/b",
            "merge_output_format": "mp4",
        }
    else:
        # without ffmpeg: the best file that already has both video and audio
        options["format"] = "best[vcodec!=none][acodec!=none]/best"

    def run() -> str:
        with _ydl(options) as ydl:
            data = _extract(ydl, body.url, download=True)
            requested: list[dict[str, Any]] = data.get("requested_downloads") or [{}]
            filepath: Optional[str] = requested[0].get("filepath")
            return filepath or ydl.prepare_filename(cast(Any, data))

    try:
        path = await to_thread.run_sync(run)
    except DownloadError as e:
        raise _error(e) from e
    channel.send_model(Progress(status="finished", percent=100, speed=None, eta=None))
    return path


# --- reveal --------------------------------------------------------------------


class FilePath(BaseModel):
    path: str


@commands.command()
async def reveal(body: FilePath, app_handle: AppHandle) -> None:
    """Show a downloaded file in Finder / Explorer / the file manager."""
    path = Path(body.path).resolve()
    downloads = Manager.path(app_handle).download_dir().resolve()
    if downloads not in path.parents or not path.exists():
        raise InvokeException("only downloaded files can be revealed")
    if sys.platform == "darwin":
        await run_process(["open", "-R", str(path)], check=False)
    elif sys.platform == "win32":
        await run_process(["explorer", f"/select,{path}"], check=False)
    else:
        await run_process(["xdg-open", str(path.parent)], check=False)


def main() -> int:
    """Run the app."""
    with start_blocking_portal("asyncio") as portal:
        app = builder_factory().build(
            context=context_factory(SRC_TAURI_DIR),
            invoke_handler=commands.generate_handler(portal),
        )
        return app.run_return()
