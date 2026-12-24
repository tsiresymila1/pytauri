"""JPEG frames in, H.264 MP4 out, with the ffmpeg shipped by imageio-ffmpeg."""

import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

from scene_viewer.errors import SceneError


class Recorder:
    """Pipes frames into ffmpeg as they come: memory stays flat whatever the length."""

    def __init__(self, out: Path, fps: int = 30) -> None:
        if not 1 <= fps <= 120:
            raise SceneError("fps must be between 1 and 120")
        if out.suffix.lower() != ".mp4":
            raise SceneError("the video must be a .mp4 file")
        self.out = out
        self.frames = 0
        # fmt: off
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
            "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            # yuv420p needs even sizes
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", str(out),
        ]
        # fmt: on
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
            # no console window flashing on Windows (GUI app)
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if sys.platform == "win32"
            else 0,
        )

    def write(self, jpeg: bytes) -> None:
        assert self.proc.stdin is not None
        try:
            self.proc.stdin.write(jpeg)
        except BrokenPipeError:
            raise SceneError(self._error()) from None
        self.frames += 1

    def close(self) -> Path:
        if self.frames == 0:
            self.abort()
            raise SceneError("no frame was recorded")
        assert self.proc.stdin is not None
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise SceneError(self._error())
        return self.out

    def abort(self) -> None:
        self.proc.kill()
        self.proc.wait()
        self.out.unlink(missing_ok=True)

    def _error(self) -> str:
        assert self.proc.stderr is not None
        self.proc.wait()
        return (
            self.proc.stderr.read().decode(errors="replace").strip() or "ffmpeg failed"
        )
