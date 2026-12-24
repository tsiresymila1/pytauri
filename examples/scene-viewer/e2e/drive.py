"""Use Scene Viewer like an architect, then report: `<python or app> e2e/drive.py scene_viewer [dir]`.

Opens the sample house, selects a wall, hides a storey, cuts a plan, turns the sun, and
exports a 2 s video (to a temporary file: a script cannot answer the native dialogs).
Pictures of the view go to `dir` when given. Bundled app: `pytauri-next build --smoke
e2e/drive.py` (macOS).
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

OUT = Path(tempfile.mkdtemp()) / "e2e.mp4"

JS = r"""
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const report = (payload) =>
    window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload });
  const seen = {};
  const shots = [];
  try {
    const { viewer, picker, selection, section, exportVideo } = window.sceneViewer;
    const byId = (id) => document.getElementById(id);
    const { canvas } = viewer;
    const shot = () => {
      viewer.controls.update();
      viewer.render();
      const copy = Object.assign(document.createElement("canvas"), { width: canvas.width, height: canvas.height });
      copy.getContext("2d").drawImage(canvas, 0, 0);
      shots.push(copy.toDataURL("image/jpeg", 0.9));
    };
    const set = (id, value) => { byId(id).value = value; byId(id).dispatchEvent(new Event("input")); };
    viewer.pause();
    seen.title = byId("title").textContent;
    seen.stats = byId("stats").textContent;
    seen.schedule = byId("schedule-content").innerText || byId("schedule-content").textContent;
    seen.sunset = byId("sun-set").textContent;
    shot();

    const box = canvas.getBoundingClientRect();
    for (let y = 0.5; y < 0.8 && !seen.hit; y += 0.05) {
      const hit = picker.at(box.left + box.width * 0.45, box.top + box.height * y);
      if (hit?.element != null) { seen.hit = hit.element; selection.set(hit.element); }
    }
    await sleep(700);
    seen.details = byId("details-content").textContent;
    shot();
    selection.set(null);

    // the edge of the terrace, 7 m, whose corners attract the pointer
    byId("measure").click();
    const corner = (x, z) => {
      const at = viewer.camera.position.clone().set(x, -0.05, z);
      const page = picker.toPage(at);
      const e = { clientX: box.left + page.x, clientY: box.top + page.y, bubbles: true };
      canvas.dispatchEvent(new PointerEvent("pointerdown", e));
      canvas.dispatchEvent(new PointerEvent("pointerup", e));
    };
    corner(1.06, 3.12); corner(7.94, 3.12); // clicks a little inside
    seen.measure = byId("status").textContent;
    byId("measure").click();

    const [first] = document.querySelectorAll("#tree > details > summary > input");
    first.click(); shot(); first.click();

    section.plan(0); shot();
    section.reset(); section.set("northSouth", -4.2); shot();
    section.reset(); set("sun-hour", "19.2"); shot();
    set("sun-hour", "14.5");
    viewer.play();

    byId("add").click();
    viewer.camera.position.multiplyScalar(0.8);
    byId("add").click();
    byId("duration").value = "2";
    await exportVideo(OUT);
  } catch (e) {
    seen.error = String(e) + " " + e.stack;
  }
  await report(JSON.stringify({
    backend: document.getElementById("backend").textContent, ...seen,
    status: document.getElementById("status").textContent, shots,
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
    "pictures drawn": len(sizes) == 6 and min(sizes) > 30,
    "video exported": result.get("status", "").startswith("Video saved"),
    "60 frames": count == 60,
    "frames not black": brightness > 30,
}
report = {
    "exit": code,
    **result,
    "brightness": round(brightness, 1),
    "pictures": sizes,
    **checks,
}
print(json.dumps(report), flush=True)
sys.exit(0 if all(checks.values()) else 1)
