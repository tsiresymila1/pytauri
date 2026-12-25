"""Downloads on Android, where there is no ffmpeg and no Downloads folder to write in.

`android/MediaPlugin.kt` merges the picture and the sound, and hands the file to Android.
"""

import mimetypes
from pathlib import Path
from typing import Any

from pytauri_wheel import InvokeException
from pytauri_wheel.android import AndroidPlugin, AndroidPluginError

_media = AndroidPlugin("media")


def formats(limit: str, *, audio: bool) -> str:
    """yt-dlp's `format`: H.264 and AAC, in two files (`,`), that Android can merge."""
    sound = "ba[ext=m4a]"
    return sound if audio else f"bv*{limit}[ext=mp4][vcodec^=avc1],{sound}"


def finish(data: dict[str, Any]) -> str:
    """Merge what yt-dlp downloaded, put it in Downloads; returns its `content://` address."""
    files = [Path(d["filepath"]) for d in data["requested_downloads"]]
    # "title [id].134.mp4" -> "title [id].mp4"
    output = files[0].with_suffix("").with_suffix(files[0].suffix)
    try:
        if len(files) == 2:
            video, audio = map(str, files)
            _media.call_sync(
                "merge", {"video": video, "audio": audio, "output": str(output)}
            )
        else:
            files[0].rename(output)
        published = _media.call_sync(
            "publish", {"path": str(output), "mime": _mime(output.name)}
        )
    except AndroidPluginError as e:
        raise InvokeException(str(e)) from e
    finally:
        for file in {*files, output}:
            file.unlink(missing_ok=True)
    return str(published["uri"])


async def show(uri: str) -> None:
    """Open a downloaded file in the user's player."""
    if not uri.startswith("content://media/"):
        raise InvokeException("only downloaded files can be opened")
    try:
        await _media.call("open", {"uri": uri, "mime": "video/*"})
    except AndroidPluginError as e:
        raise InvokeException(str(e)) from e


def _mime(name: str) -> str:
    return mimetypes.guess_type(name)[0] or "video/mp4"
