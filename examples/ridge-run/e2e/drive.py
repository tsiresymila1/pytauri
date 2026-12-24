"""Play Ridge Run in the real app, then report: `<python or app> e2e/drive.py ridge_run [dir]`.

The autopilot drives a full lap (faster than real time); the lap must be saved by
Python. Pictures of the run are written to `dir` when given. Records go to a temporary
file, not the player's. Bundled app: `pytauri-next build --smoke e2e/drive.py` (macOS).
"""

import base64
import importlib
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

package = sys.argv[1] if len(sys.argv) > 1 else "ridge_run"
app_module: Any = importlib.import_module(package)

from pytauri import Listener, Manager  # noqa: E402
from pytauri_wheel import lib as wheel_lib  # noqa: E402

db = importlib.import_module(f"{package}.db")
RECORDS = Path(tempfile.mkdtemp()) / "records.sqlite"
real_init = db.init
db.init = lambda _path: real_init(RECORDS)

TOWN = 566  # its first point on this road
# what to photograph; see `Shot` in src/e2e.ts
VIEWS = [
    {"seconds": 2},
    {"at": TOWN + 4, "seconds": 3},
    {"at": TOWN + 24, "seconds": 2, "view": "far"},
    {"at": TOWN + 60, "seconds": 2, "view": "bonnet"},
    {"at": TOWN + 10, "seconds": 2, "view": "driver"},
    {"at": TOWN + 40, "seconds": 2, "view": "roadside"},
    {"at": TOWN + 20, "seconds": 2, "moment": "dusk"},
    {"at": TOWN + 50, "seconds": 2, "moment": "night"},
    {"at": 200, "seconds": 2, "moment": "night", "view": "far"},
]
QUICK_VIEWS = [
    {"at": TOWN + 4, "seconds": 0.3, "view": view} for view in ("chase", "driver")
]
QUICK = bool(os.environ.get("E2E_QUICK"))  # no GPU: two pictures, no benchmark
PATIENCE = 420 if QUICK else 120  # seconds: the first frame is slow without a GPU
SETUP = f"const VIEWS = {json.dumps(QUICK_VIEWS if QUICK else VIEWS)}, QUICK = {json.dumps(QUICK)};"

JS = (
    SETUP
    + r"""
(async () => {
  const report = (payload) =>
    window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload });
  try {
    const { lap, shot, traffic, rules, bench, backend } = window.ridgeRun;
    const result = await lap();
    await traffic("heavy");
    const rulesOf = rules();
    await traffic("heavy");
    const frame_ms = QUICK ? null : { "1280x720": await bench(1280, 720), "2560x1440": await bench(2560, 1440) };
    await report(JSON.stringify({ backend, ...result, rules: rulesOf, frame_ms, shots: VIEWS.map(shot) }));
  } catch (e) {
    await report(JSON.stringify({ error: String(e) + " " + e.stack }));
  }
})();
"""
)

# when the page never gets ready: what it shows, and what it can draw with
WHY = r"""
(async () => {
  const gl = document.createElement("canvas").getContext("webgl2");
  const info = gl?.getExtension("WEBGL_debug_renderer_info");
  window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload: JSON.stringify({
    error: "the page did not get ready",
    shows: document.getElementById("record").textContent,
    webgl2: gl ? gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER) : "none",
    webgpu: !!navigator.gpu,
    agent: navigator.userAgent,
  })});
})();
"""

result: dict[str, Any] = {}


def drive(handle: Any) -> None:
    def on_report(event: Any) -> None:
        result.update(json.loads(json.loads(event.payload)))
        handle.exit(0)

    try:
        Listener.listen(handle, "e2e", on_report)
        ready = threading.Event()
        Listener.listen(handle, "e2e-ready", lambda _: ready.set())
        started = time.monotonic()
        while time.monotonic() - started < PATIENCE:
            window = Manager.get_webview_window(handle, "main")
            if window is not None:
                window.eval(
                    "window.ridgeRun && window.__TAURI_INTERNALS__.invoke("
                    '"plugin:event|emit", {event: "e2e-ready", payload: ""})'
                )
            if ready.wait(0.5):
                result["ready_s"] = round(time.monotonic() - started, 1)
                break
        else:
            window.eval(WHY)
            time.sleep(10)
        window.eval(JS)
        time.sleep(PATIENCE)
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

shots = result.pop("shots", [])
for i, shot in enumerate(shots):
    jpeg = base64.b64decode(shot.pop("jpeg").split(",", 1)[1])
    shot["jpeg_kb"] = len(jpeg) // 1000
    if len(sys.argv) > 2:
        Path(sys.argv[2], f"shot{i}.jpg").write_bytes(jpeg)
records = importlib.import_module(f"{package}.services.records")
saved = records.get(7)
rules = result.get("rules", {})
checks = {
    "lap driven": bool(result.get("time_ms")),
    "lap saved by Python": saved is not None and saved.time_ms == result.get("time_ms"),
    "cars collide": rules.get("shock", 0) > 1 and rules.get("closest", 0) > 3,
    "a red light costs 5 s": round(rules.get("penalty", 0)) == 5,
    # a flat colour compresses to a few kB
    "pictures drawn": bool(shots) and all(s["jpeg_kb"] > 30 for s in shots),
}
print(json.dumps({"exit": code, **result, "shots": shots, **checks}), flush=True)
sys.exit(0 if all(checks.values()) else 1)
