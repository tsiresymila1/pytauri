"""Video Downloader: a pytauri-next example app built on yt-dlp.

- `search`: videos matching a query (YouTube search)
- `video`: one video's details, its qualities and a stream to watch it in the app
- `download`: downloads into the user's Downloads folder at a chosen quality,
  streaming progress to the frontend through a channel
- `reveal`: shows a downloaded file in the file manager

yt-dlp blocks while it works: every call runs in a worker thread
(`anyio.to_thread.run_sync`), so searches and downloads run side by side.
"""

import os
import shutil
import sys
from pathlib import Path
from typing import Any, Literal, Optional, cast

import yt_dlp
from anyio import from_thread, get_cancelled_exc_class, run_process, to_thread
from pydantic import BaseModel
from pytauri_wheel import (
    AppHandle,
    Commands,
    InvokeException,
    JavaScriptChannelId,
    Manager,
    WebviewWindow,
    run,
)
from yt_dlp.utils import DownloadCancelled, DownloadError

IS_ANDROID = sys.platform == "android"
if IS_ANDROID:
    from video_downloader import phone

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

commands = Commands()  # next to app.toml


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
        ffmpeg=IS_ANDROID or shutil.which("ffmpeg") is not None,
        js=shutil.which("deno") is not None or shutil.which("node") is not None,
    )


# --- search ------------------------------------------------------------------


class Query(BaseModel):
    query: str
    browser: Optional[Browser] = None


class VideoCard(BaseModel):
    id: str
    url: str
    title: str
    channel: Optional[str]
    duration: Optional[float]
    views: Optional[int]
    thumbnail: str


def _thumbnail(video_id: str) -> str:
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


@commands.command()
async def search(body: Query) -> list[VideoCard]:
    """The first 24 YouTube videos for `query` (live streams and channels left out)."""
    options = _base_options(body.browser) | {"extract_flat": "in_playlist"}

    def extract() -> dict[str, Any]:
        with _ydl(options) as ydl:
            return _extract(ydl, f"ytsearch24:{body.query}", download=False)

    try:
        data = await to_thread.run_sync(extract)
    except DownloadError as e:
        raise _error(e) from e
    return [
        VideoCard(
            id=entry["id"],
            url=entry.get("url") or f"https://www.youtube.com/watch?v={entry['id']}",
            title=entry.get("title") or "",
            channel=entry.get("channel") or entry.get("uploader"),
            duration=entry.get("duration"),
            views=entry.get("view_count"),
            thumbnail=_thumbnail(entry["id"]),
        )
        for entry in data.get("entries") or []
        if entry.get("id")
        and entry.get("duration")
        and entry.get("live_status") is None
    ]


# --- video ---------------------------------------------------------------------


class Url(BaseModel):
    url: str
    browser: Optional[Browser] = None
    """Use the cookies of this browser."""


Quality = Literal["best", "2160", "1440", "1080", "720", "480", "360", "audio"]


class Video(BaseModel):
    id: str
    title: str
    channel: Optional[str]
    duration: Optional[float]
    views: Optional[int]
    likes: Optional[int]
    uploaded: Optional[str]
    """YYYY-MM-DD."""
    description: str
    thumbnail: Optional[str]
    site: str
    qualities: list[Quality]
    """What `download` can get, best first."""
    stream: Optional[str]
    """A file with picture and sound, to watch the video in the app (often 360p)."""


@commands.command()
async def video(body: Url) -> Video:
    options = _base_options(body.browser) | {
        # the stream to watch: one file with picture and sound, mp4 for the webview
        # (some videos have none: separate streams then, and no `url` to watch)
        "format": "best[vcodec!=none][acodec!=none][ext=mp4]/best[vcodec!=none][acodec!=none]/bv*+ba/b",
    }

    def extract() -> dict[str, Any]:
        with _ydl(options) as ydl:
            return _extract(ydl, body.url, download=False)

    try:
        data = await to_thread.run_sync(extract)
    except DownloadError as e:
        raise _error(e) from e
    heights = {f.get("height") or 0 for f in data.get("formats") or []}
    qualities: list[Quality] = ["best"]
    qualities += [
        q for q in ("2160", "1440", "1080", "720", "480", "360") if int(q) in heights
    ]
    qualities.append("audio")
    uploaded = data.get("upload_date")
    return Video(
        id=data.get("id") or "",
        title=data.get("title") or body.url,
        channel=data.get("channel") or data.get("uploader"),
        duration=data.get("duration"),
        views=data.get("view_count"),
        likes=data.get("like_count"),
        uploaded=f"{uploaded[:4]}-{uploaded[4:6]}-{uploaded[6:]}" if uploaded else None,
        description=data.get("description") or "",
        thumbnail=data.get("thumbnail"),
        site=data.get("extractor_key") or "",
        qualities=qualities,
        stream=data.get("url"),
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
    id: str
    """Names the download for `cancel`."""
    quality: Quality = "best"
    channel: JavaScriptChannelId[Progress]


_cancelled: set[str] = set()
"""Downloads asked to stop: their progress hook raises `DownloadCancelled`."""


def _format(quality: Quality) -> dict[str, Any]:
    """yt-dlp options picking the streams of `quality`."""
    limit = "" if quality in ("best", "audio") else f"[height<={quality}]"
    if IS_ANDROID:
        return {"format": phone.formats(limit, audio=quality == "audio")}
    if quality == "audio":
        return {"format": "bestaudio[ext=m4a]/bestaudio"}
    if shutil.which("ffmpeg"):
        # H.264 + AAC first: VP9/Opus in an .mp4 show no picture in QuickTime and
        # many players. YouTube has H.264 up to 1080p; higher resolutions stay VP9.
        return {
            "format": f"bv*{limit}[vcodec^=avc1]+ba[acodec^=mp4a]/bv*{limit}+ba/b{limit}",
            "merge_output_format": "mp4",
        }
    # without ffmpeg: the best file that already has both video and audio
    return {"format": f"best{limit}[vcodec!=none][acodec!=none]/best{limit}/best"}


def _progress(d: dict[str, Any]) -> Progress:
    """A yt-dlp progress update, for the frontend."""
    if d["status"] == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        done = d.get("downloaded_bytes") or 0
        eta = d.get("eta")  # an estimate: sometimes a float
        return Progress(
            status="downloading",
            percent=100 * done / total if total else 0,
            speed=d.get("speed"),
            eta=None if eta is None else round(eta),
        )
    # a stream is done; merging/converting may follow
    return Progress(status="processing", percent=100, speed=None, eta=None)


@commands.command()
async def download(
    body: DownloadRequest, app_handle: AppHandle, webview_window: WebviewWindow
) -> str:
    """Download into the Downloads folder; returns the path of the file."""
    channel = body.channel.channel_on(webview_window.as_ref_webview())
    paths = Manager.path(app_handle)
    out_dir = paths.app_cache_dir() if IS_ANDROID else paths.download_dir()
    # Android: the picture and the sound in two files, merged at the end
    name = "%(title)s [%(id)s]" + (".%(format_id)s" if IS_ANDROID else "")

    partial: set[str] = set()  # the `.part` files, removed if the download stops

    def hook(d: dict[str, Any]) -> None:
        if d.get("tmpfilename"):
            partial.add(d["tmpfilename"])
        # stop when the user cancels, or when the app closes (the command is cancelled)
        if body.id in _cancelled:
            raise DownloadCancelled("cancelled")
        from_thread.check_cancelled()
        channel.send_model(_progress(d))

    options = (
        _base_options(body.browser)
        | {
            "outtmpl": str(out_dir / f"{name}.%(ext)s"),
            "progress_hooks": [hook],
        }
        | _format(body.quality)
    )

    def run() -> str:
        with _ydl(options) as ydl:
            data = _extract(ydl, body.url, download=True)
            if IS_ANDROID:
                return phone.finish(data)
            requested: list[dict[str, Any]] = data.get("requested_downloads") or [{}]
            filepath: Optional[str] = requested[0].get("filepath")
            return filepath or ydl.prepare_filename(cast(Any, data))

    _cancelled.discard(body.id)
    try:
        path = await to_thread.run_sync(run)
    except (DownloadCancelled, get_cancelled_exc_class()) as e:
        for part in partial:
            Path(part).unlink(missing_ok=True)
        if isinstance(e, DownloadCancelled):
            raise InvokeException("cancelled") from e
        raise
    except DownloadError as e:
        raise _error(e) from e
    finally:
        _cancelled.discard(body.id)
    channel.send_model(Progress(status="finished", percent=100, speed=None, eta=None))
    return path


class DownloadId(BaseModel):
    id: str


@commands.command()
async def cancel(body: DownloadId) -> None:
    """Stop a running download (it stops at its next progress update)."""
    _cancelled.add(body.id)


# --- reveal --------------------------------------------------------------------


class FilePath(BaseModel):
    path: str


@commands.command()
async def reveal(body: FilePath, app_handle: AppHandle) -> None:
    """Show a downloaded file in Finder / Explorer / the file manager."""
    if IS_ANDROID:
        return await phone.show(body.path)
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
    return run(commands)
