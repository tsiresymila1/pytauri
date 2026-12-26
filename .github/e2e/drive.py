"""Drive an app made by `pytauri-next new` like a user, then report.

Run it with the bundled Python: `<app executable> drive.py <package>`. It types a
name and submits the form (command), reads the time pushed by the background task
(event), opens the Settings and clicks "Count" (channel), then prints the checks as JSON.
"""

import importlib
import json
import os
import re
import sys
import threading
import time
from typing import Any

T0 = time.monotonic()  # Python is up: startup time counts from here
package = sys.argv[1]
app_module: Any = importlib.import_module(package)

from pytauri import Listener, Manager  # noqa: E402

JS = r"""
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const input = document.querySelector("input");
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, "Ada");
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await sleep(200);
  document.querySelector("form").requestSubmit();
  await sleep(1000);
  const home = document.body.innerText;
  document.querySelector('nav a[href="#/settings"]').click();
  await sleep(300);
  [...document.querySelectorAll("button")].find((b) => b.textContent.startsWith("Count")).click();
  await sleep(3500);
  await window.__TAURI_INTERNALS__.invoke("plugin:event|emit", { event: "e2e", payload: home + document.body.innerText });
})();
"""

result: dict[str, str] = {}


def drive(handle: Any) -> None:
    """Wait for the page, run `JS`, exit with the report (or after a timeout)."""

    def on_report(event: Any) -> None:
        result["text"] = json.loads(event.payload)
        handle.exit(0)

    try:
        Listener.listen(handle, "e2e", on_report)
        window = None
        for _ in range(60):  # the window may take a while (e.g. WebView2 on CI)
            window = Manager.get_webview_window(handle, "main")
            if window is not None:
                break
            time.sleep(1)
        assert window is not None, "no main window after 60s"
        # page loaded and the IPC answering: what a user waits for
        Listener.listen(
            handle,
            "e2e-ready",
            lambda _: result.setdefault("ready", f"{time.monotonic() - T0:.2f}"),
        )
        for _ in range(100):
            window.eval(
                'window.__TAURI_INTERNALS__.invoke("plugin:event|emit", {event: "e2e-ready", payload: document.readyState})'
            )
            time.sleep(0.1)
            if "ready" in result:
                break
        time.sleep(6)  # let the page load and a few ticks arrive
        window.eval(JS)
        time.sleep(60)
    except BaseException:
        import traceback  # noqa: PLC0415

        traceback.print_exc()
    handle.exit(1)  # error or timeout: never leave the app running


# `run()` builds the app with `pytauri_wheel.lib.builder_factory`; older apps import it
from pytauri_wheel import lib as wheel_lib  # noqa: E402

real_factory = wheel_lib.builder_factory


class _Builder:
    def __init__(self) -> None:
        self._builder = real_factory()

    def build(self, **kwargs: Any) -> Any:
        app = self._builder.build(**kwargs)
        threading.Thread(target=drive, args=(app.handle(),), daemon=True).start()
        return app


wheel_lib.builder_factory = _Builder  # pyright: ignore[reportAttributeAccessIssue]
if hasattr(app_module, "builder_factory"):
    app_module.builder_factory = _Builder
code = app_module.main()
text = result.get("text", "")
checks = {
    "command greet": "Hello, Ada!" in text,
    "channel count": "Count: 10" in text,
    "event tick": re.search(r"Python time: \d\d:\d\d:\d\d", text) is not None,
}
report = json.dumps({"exit": code, "startup_s": result.get("ready"), **checks})
if summary := os.environ.get("GITHUB_STEP_SUMMARY"):  # shown on the run's page
    with open(summary, "a", encoding="utf-8") as f:
        f.write(f"- `{sys.executable}`: ready in {result.get('ready')} s\n")
print(report, flush=True)
if len(sys.argv) > 2:  # e.g. Windows `pythonw`: no stdout
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(report)
sys.exit(0 if all(checks.values()) else 1)
