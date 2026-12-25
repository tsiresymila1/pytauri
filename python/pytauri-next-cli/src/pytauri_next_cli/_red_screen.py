"""The errors of `pytauri-next dev` on the screen of the app, over its page. Not a public API.

In the process of the app, and only in dev: a built app never has this file.
"""

from __future__ import annotations

import json
import logging
import threading
import traceback
from pathlib import Path
from typing import Any

_JS = """
(() => {
  const error = __ERROR__;
  const id = "pytauri-red-screen";
  const state = (window.__pytauriRedScreen ??= { closed: null });
  if (!state.listening) {
    state.listening = true;
    const page = (reason) => {
      const text = String(reason?.stack || reason?.message || reason);
      // Python's own errors are shown already; the other is a harmless one of browsers
      if (/Traceback|ResizeObserver/.test(text)) return;
      draw({ title: "Error in the page", message: String(reason?.message || reason), where: "",
             trace: text, note: "", key: text });
    };
    addEventListener("error", (e) => e.error && page(e.error));
    addEventListener("unhandledrejection", (e) => page(e.reason));
  }
  function draw(error) {
    document.getElementById(id)?.remove();
    if (state.closed === error.key) return;
    const host = document.createElement("div");
    host.id = id;
    host.dataset.key = error.key;
    const root = host.attachShadow({ mode: "open" });
    const add = (parent, tag, css, text) => {
      const node = document.createElement(tag);
      node.style.cssText = css;
      if (text !== undefined) node.textContent = text;
      parent.append(node);
      return node;
    };
    const box = add(root, "section",
      "position:fixed;inset:0;z-index:2147483647;overflow:auto;box-sizing:border-box;" +
      "padding:max(24px,env(safe-area-inset-top)) 20px 24px;background:#8e1b1b;color:#fff;" +
      "font:16px/1.5 system-ui,sans-serif;text-align:left");
    box.setAttribute("role", "alertdialog");
    box.setAttribute("aria-label", error.title);
    const mono = "font-family:ui-monospace,Menlo,Consolas,monospace;overflow-wrap:anywhere;";
    add(box, "p", "margin:0;opacity:.85", error.title);
    add(box, "h1", mono + "margin:4px 0 16px;font-size:20px;line-height:1.35;white-space:pre-wrap",
        error.message);
    if (error.where) add(box, "p", mono + "margin:0 0 16px;font-size:15px;color:#ffe08a;white-space:pre-wrap",
        error.where);
    if (error.note) add(box, "p", "margin:0 0 16px", error.note);
    const buttons = add(box, "div", "display:flex;gap:12px;margin:0 0 16px");
    const button = (label, action) => {
      const node = add(buttons, "button",
        "min-height:48px;padding:0 20px;border:0;border-radius:8px;background:#fff;color:#8e1b1b;" +
        "font:inherit;font-weight:600", label);
      node.onclick = () => action(node);
    };
    button("Close", () => { state.closed = error.key; host.remove(); });
    button("Copy", (node) => {
      const area = add(box, "textarea", "position:fixed;opacity:0");
      area.value = error.message + "\\n\\n" + error.trace;
      area.select();
      document.execCommand("copy");
      area.remove();
      node.textContent = "Copied";
    });
    add(box, "pre", mono + "margin:0;font-size:12px;line-height:1.5;white-space:pre-wrap;opacity:.9",
        error.trace);
    document.documentElement.append(host);
  }
  const shown = document.getElementById(id);
  if (error === null) {
    if (shown && state.python) shown.remove();
    state.python = false;
    state.closed = null;
  } else if (shown?.dataset.key !== error.key && state.closed !== error.key) {
    state.python = true;
    draw(error);
  }
})();
"""


class RedScreen(logging.Handler):
    """Shows the last error of Python, until the code is fixed.

    A handler of `logging`: pytauri logs what fails in a command or in a background task.
    """

    def __init__(self, root: Path) -> None:
        """`root`: the directory of the app's code, whose lines are put forward."""
        super().__init__(logging.ERROR)
        self.root = root.resolve()
        self.error: dict[str, str] | None = None
        self._changed = threading.Event()
        self._count = 0

    def start(self) -> None:
        """Watch the errors of the app."""
        for name in ("pytauri", "pytauri_wheel", "pytauri_utils"):
            logging.getLogger(name).addHandler(self)
        threading.Thread(target=self._run, name="red screen", daemon=True).start()

    def emit(self, record: logging.LogRecord) -> None:
        """An error of pytauri with its exception."""
        if record.exc_info and record.exc_info[1] is not None:
            title = record.getMessage()
            if title.startswith("invoke_handler"):
                title = "Error in a command"
            self.show_exception(title[:1].upper() + title[1:], record.exc_info[1])

    def show_exception(self, title: str, error: BaseException, note: str = "") -> None:
        """Show an exception, with the line of the app that raised it."""
        frames = list(traceback.extract_tb(error.__traceback__))
        mine = [f for f in frames if self._is_mine(f.filename)]
        where = ""
        if isinstance(error, SyntaxError):
            where = f"{self._short(error.filename or '')}:{error.lineno}"
        elif mine:
            last = mine[-1]
            where = f"{self._short(last.filename)}:{last.lineno} in {last.name}"
            where += f"\n{last.line}" if last.line else ""
        self.show(
            title,
            "".join(traceback.format_exception_only(type(error), error)).strip(),
            where=where,
            trace=self._trace(frames, error),
            note=note,
        )

    def show(
        self,
        title: str,
        message: str,
        *,
        where: str = "",
        trace: str = "",
        note: str = "",
    ) -> None:
        """Show an error."""
        self._count += 1  # the same error again is shown again, even if it was closed
        self.error = {
            "title": title,
            "message": message,
            "where": where,
            "trace": trace,
            "note": note,
            "key": str(self._count),
        }
        self._changed.set()

    def clear(self) -> None:
        """The code was fixed."""
        self.error = None
        self._changed.set()

    def _is_mine(self, file: str) -> bool:
        return self.root in Path(file).resolve().parents

    def _short(self, file: str) -> str:
        path = Path(file).resolve()
        return path.relative_to(self.root).as_posix() if self._is_mine(file) else file

    @staticmethod
    def _trace(frames: list[traceback.FrameSummary], error: BaseException) -> str:
        """The traceback, without the lines of pytauri itself."""
        ours = ("pytauri", "pytauri_wheel", "pytauri_next_cli", "anyio")
        kept = [f for f in frames if Path(f.filename).parent.name not in ours]
        lines = traceback.format_list(kept)
        return "".join([*lines, *traceback.format_exception_only(type(error), error)])

    def _run(self) -> None:
        while True:
            # again and again: the page may not be ready, or it was reloaded
            self._changed.wait(1)
            self._changed.clear()
            script = _JS.replace("__ERROR__", json.dumps(self.error))
            try:
                self._eval(script)
            except Exception:  # the app is starting, or it exits
                pass

    @staticmethod
    def _eval(script: str) -> Any:
        from pytauri import Manager  # noqa: PLC0415
        from pytauri_wheel.lib import current_app  # noqa: PLC0415

        for window in Manager.webview_windows(current_app()).values():
            window.eval(script)
