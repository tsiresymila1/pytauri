"""The errors shown over the page in dev."""

import json
import logging
import sys
from pathlib import Path

import pytest
from pytauri_next_cli._red_screen import _JS, RedScreen


@pytest.fixture
def app(tmp_path: Path) -> Path:
    path = tmp_path / "my_app" / "api.py"
    path.parent.mkdir()
    path.write_text("def total():\n    return 1 / 0\n", "utf-8")
    return path


def _fail(path: Path) -> BaseException:
    names: dict[str, object] = {}
    exec(compile(path.read_text("utf-8"), str(path), "exec"), names)
    try:
        names["total"]()  # type: ignore[operator]
    except ZeroDivisionError as e:
        return e
    raise AssertionError


def test_an_error_of_a_command_points_at_the_line_of_the_app(app: Path) -> None:
    screen = RedScreen(app.parent.parent)
    log = logging.getLogger("pytauri.test")
    log.addHandler(screen)
    log.propagate = False
    log.error("invoke_handler <f>: `total` raised an exception", exc_info=_fail(app))
    assert screen.error is not None
    assert screen.error["title"] == "Error in a command"
    assert screen.error["message"] == "ZeroDivisionError: division by zero"
    assert screen.error["where"] == "my_app/api.py:2 in total\nreturn 1 / 0"
    first = screen.error["key"]
    log.error("again", exc_info=_fail(app))
    assert screen.error["key"] != first  # shown again, even if it was closed
    log.error("no exception")
    assert screen.error["title"] == "Again"
    screen.clear()
    assert screen.error is None


def test_the_frames_of_pytauri_are_left_out(app: Path, tmp_path: Path) -> None:
    tool = tmp_path / "pytauri_wheel" / "lib.py"
    tool.parent.mkdir()
    tool.write_text("def call(f):\n    f()\n", "utf-8")
    names: dict[str, object] = {}
    exec(compile(tool.read_text("utf-8"), str(tool), "exec"), names)
    screen = RedScreen(app.parent.parent)
    code: dict[str, object] = {}
    exec(compile(app.read_text("utf-8"), str(app), "exec"), code)
    try:
        names["call"](code["total"])  # type: ignore[operator]
    except ZeroDivisionError as e:
        screen.show_exception("x", e)
    assert screen.error is not None
    assert "lib.py" not in screen.error["trace"]
    assert "api.py" in screen.error["trace"]


def test_a_message_cannot_break_out_of_the_script() -> None:
    text = chr(34) + "); alert(1); (</script>" + chr(0x2028)
    script = _JS.replace("__ERROR__", json.dumps({"message": text}))
    assert text not in script
    assert "innerHTML" not in _JS


def test_it_never_stops_the_app(monkeypatch: pytest.MonkeyPatch, app: Path) -> None:
    def fail(_: str) -> None:
        raise RuntimeError("the app is not started")

    monkeypatch.setattr(RedScreen, "_eval", staticmethod(fail))
    screen = RedScreen(app.parent)
    screen.start()
    screen.show("a", "b")
    assert screen.error is not None
    assert sys.modules
