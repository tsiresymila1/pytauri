"""Use Scene Viewer like an architect, then report: `<python or app> e2e/drive.py scene_viewer [dir]`.

What is done in the page is in `steps.js`. Its files are temporary, and its pictures go to
`dir` when given. Bundled app: `pytauri-next build --smoke e2e/drive.py` (macOS).
"""

import base64
import importlib
import json
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np

package = sys.argv[1] if len(sys.argv) > 1 else "scene_viewer"
app_module: Any = importlib.import_module(package)

from pytauri import Listener, Manager  # noqa: E402
from pytauri_wheel import lib as wheel_lib  # noqa: E402

TMP = Path(tempfile.mkdtemp())
OUT, PHOTO, FILM = TMP / "e2e.mp4", TMP / "été.jpg", TMP / "visit.mp4"

JS = Path(__file__).with_name("steps.js").read_text("utf-8")
FILES = {"OUT": OUT, "PHOTO": PHOTO, "FILM": FILM, "PROJECT": TMP / "a.scene"}
for name, file in FILES.items():
    JS = JS.replace(f'"{name}"', json.dumps(str(file)))

result: dict[str, Any] = {}
saved: dict[str, int] = {}


def drive(handle: Any) -> None:
    def on_report(event: Any) -> None:
        report = json.loads(json.loads(event.payload))
        if report.get("saved"):  # half way: what the app has written by itself
            file = next((TMP / "projects").glob("*.json"), None)
            project = json.loads(file.read_text("utf-8")) if file else {}
            saved.update({k: len(v) for k, v in project.items() if isinstance(v, list)})
            return
        result.update(report)
        handle.exit(0)

    try:
        Listener.listen(handle, "e2e", on_report)
        for _ in range(60):
            window = Manager.get_webview_window(handle, "main")
            if window is not None:
                break
            time.sleep(1)
        else:
            raise RuntimeError("no main window after 60s")
        # wait for the page: WebGPU ready and the demo scene shown (`sceneViewer` set)
        ready = threading.Event()
        Listener.listen(handle, "e2e-ready", lambda _: ready.set())
        for _ in range(360):
            window.eval(
                'window.sceneViewer && window.__TAURI_INTERNALS__.invoke("plugin:event|emit", {event: "e2e-ready", payload: ""})'
            )
            if ready.wait(0.5):
                break
        else:
            raise RuntimeError("the page did not get ready in 180s")
        window.eval(JS)
        time.sleep(500)
    except BaseException:
        import traceback  # noqa: PLC0415

        traceback.print_exc()
    handle.exit(1)


# not among the projects of the person who runs this
for module in ("scene", "project"):
    importlib.import_module(f"{package}.api.{module}").data_dir = lambda _: TMP

real_factory = wheel_lib.builder_factory


class _Builder:
    def __init__(self) -> None:
        self._builder = real_factory()

    def build(self, **kwargs: Any) -> Any:
        app = self._builder.build(**kwargs)
        threading.Thread(target=drive, args=(app.handle(),), daemon=True).start()
        return app


wheel_lib.builder_factory = _Builder  # pyright: ignore[reportAttributeAccessIssue]
code = app_module.main()


def frame_stats(path: Path) -> tuple[int, float]:
    """Frame count and mean brightness of the middle frame."""
    if not path.exists():
        return 0, 0.0
    for left in (2, 1, 0):
        try:
            reader = imageio_ffmpeg.read_frames(str(path))
            meta = next(reader)
            break
        except OSError:  # it gives up after 10 s, on a computer that is still busy
            if not left:
                raise
            time.sleep(5)
    frames = [np.frombuffer(f, np.uint8) for f in reader]
    w, h = meta["size"]
    mid = frames[len(frames) // 2].reshape(h, w, 3) if frames else np.zeros(1)
    return len(frames), float(mid.mean())


def photo_size(path: Path) -> tuple[int, int]:
    if not path.exists():
        return 0, 0
    reader = imageio_ffmpeg.read_frames(str(path))
    return next(reader)["size"]


count, brightness = frame_stats(OUT)
film_count, film_brightness = frame_stats(FILM)
film_seconds = result.get("filmed", 0)
shots = result.pop("shots", [])
sizes = []
for i, shot in enumerate(shots):
    jpeg = base64.b64decode(shot.split(",", 1)[1])
    sizes.append(len(jpeg) // 1000)
    if len(sys.argv) > 2:
        Path(sys.argv[2], f"shot{i}.jpg").write_bytes(jpeg)
checks = {
    "house opened": result.get("title") == "Larch House"
    and "43 elements" in result.get("stats", ""),
    "schedule computed": "Clay tiles" in result.get("schedule", ""),
    "sun computed": result.get("sunset") == "19:46",
    "distance measured": result.get("measure") == "7.000 m",
    "element selected": "GUID" in result.get("details", ""),
    # a flat colour compresses to a few kB
    "pictures drawn": len(sizes) == 8 and min(sizes) > 20,
    "film made": count == 30 and brightness > 30,
    "photo in 4K": photo_size(PHOTO) == (3840, 2160),
    "walked to the wall": result.get("eyes") == 1.65
    and 0.2 < result.get("gap", 0) < 0.6,
    "objects placed and moved": result.get("objects") == "tree,person-walking"
    and 10 < result.get("moved", 0) < 13,
    "wall painted": result.get("painted", 0) > 0,
    "wall made taller": result.get("tall") == 4.13,
    "terrace removed": result.get("hidden") == 1,
    "rooms lit": result.get("lamps") == 12,
    "project saved": saved.get("objects") == 15 and saved.get("reshaped") == 1,
    "all selected": result.get("all") == 42,
    "all undone": result.get("undone") == 0,
    "project opened again": result.get("reopened") == f"15 {result.get('painted')} 1",
    "full screen": result.get("presenting") is True,
    # as long as the clock says, whatever the speed of the computer
    "view recorded": film_brightness > 5 and abs(film_count / 30 - film_seconds) < 0.5,
}
report = {
    "exit": code,
    **result,
    "brightness": round(brightness, 1),
    "pictures": sizes,
    "film": film_count,
    **checks,
}
print(json.dumps(report), flush=True)
sys.exit(0 if all(checks.values()) else 1)
