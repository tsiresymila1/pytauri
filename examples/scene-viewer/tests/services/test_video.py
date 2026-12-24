"""JPEG frames to MP4 through ffmpeg."""

import io
from pathlib import Path

import pytest
from scene_viewer.errors import SceneError
from scene_viewer.services.video import Recorder


def _jpeg(shade: int) -> bytes:
    # a tiny valid JPEG, encoded by ffmpeg itself (no Pillow needed)
    import subprocess  # noqa: PLC0415

    import imageio_ffmpeg  # noqa: PLC0415

    return subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x{shade:02x}{shade:02x}{shade:02x}:s=64x36",
            "-frames:v",
            "1",
            "-f",
            "mjpeg",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout


def test_frames_become_an_mp4(tmp_path: Path) -> None:
    rec = Recorder(tmp_path / "out.mp4", fps=10)
    for shade in range(0, 200, 20):
        rec.write(_jpeg(shade))
    out = rec.close()
    head = out.read_bytes()[:12]
    assert head[4:8] == b"ftyp"
    assert io.BytesIO(out.read_bytes()).getbuffer().nbytes > 500


def test_invalid_settings(tmp_path: Path) -> None:
    with pytest.raises(SceneError, match="fps"):
        Recorder(tmp_path / "a.mp4", fps=0)
    with pytest.raises(SceneError, match=".mp4"):
        Recorder(tmp_path / "a.avi")
    rec = Recorder(tmp_path / "b.mp4")
    with pytest.raises(SceneError, match="no frame"):
        rec.close()
