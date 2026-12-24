"""Drive Scene Viewer like a user, then report: `<python or app> e2e/drive.py scene_viewer`.

Loads the demo scene, adds two viewpoints, exports a 2 s video (to a temporary file:
a script cannot answer the native save dialog), and checks the MP4: real frames, not black. Run it on the
built app with `pytauri-next build --smoke e2e/drive.py` (macOS).
"""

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

OUT = Path(tempfile.mkdtemp()) / "e2e.mp4"

JS = r"""
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const report = (payload) =>
    window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload });
  try {
    const click = (id) => document.getElementById(id).click();
    click("add");
    document.getElementById("view").dispatchEvent(new WheelEvent("wheel", { deltaY: -400, bubbles: true }));
    await sleep(800);
    click("add");
    document.getElementById("duration").value = "2";
    await window.sceneViewer.exportVideo(OUT, 30);
  } catch (e) {
    document.getElementById("status").textContent = "driver: " + e;
  }
  await report(JSON.stringify({
    backend: document.getElementById("backend").textContent,
    stats: document.getElementById("stats").textContent,
    status: document.getElementById("status").textContent,
  }));
})();
""".replace("OUT", json.dumps(str(OUT)))

result: dict[str, Any] = {}


def drive(handle: Any) -> None:
    def on_report(event: Any) -> None:
        result.update(json.loads(json.loads(event.payload)))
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
        for _ in range(120):
            window.eval(
                'window.sceneViewer && window.__TAURI_INTERNALS__.invoke("plugin:event|emit", {event: "e2e-ready", payload: ""})'
            )
            if ready.wait(0.5):
                break
        else:
            raise RuntimeError("the page did not get ready in 60s")
        window.eval(JS)
        time.sleep(90)
    except BaseException:
        import traceback  # noqa: PLC0415

        traceback.print_exc()
    handle.exit(1)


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
    reader = imageio_ffmpeg.read_frames(str(path))
    meta = next(reader)
    frames = [np.frombuffer(f, np.uint8) for f in reader]
    w, h = meta["size"]
    mid = frames[len(frames) // 2].reshape(h, w, 3) if frames else np.zeros(1)
    return len(frames), float(mid.mean())


count, brightness = frame_stats(OUT)
checks = {
    "demo scene loaded": "triangles" in result.get("stats", ""),
    "video exported": result.get("status", "").startswith("Video saved"),
    "60 frames": count == 60,
    "frames not black": brightness > 30,
}
print(
    json.dumps({"exit": code, **result, "brightness": round(brightness, 1), **checks}),
    flush=True,
)
sys.exit(0 if all(checks.values()) else 1)
