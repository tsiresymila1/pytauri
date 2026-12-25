"""The door for agents: only those who read the secret come in."""

import json
import os
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from scene_viewer.agent import place
from scene_viewer.agent.door import Door, Waiting
from scene_viewer.agent.link import AppError, Link
from scene_viewer.errors import SceneError


def _answer(tool: str, arguments: dict[str, Any]) -> Any:
    if tool == "break":
        raise SceneError("it broke")
    return {"tool": tool, **arguments}


@pytest.fixture
def door(tmp_path: Path) -> Iterator[Door]:
    door = Door(tmp_path / "doors/1/door.json", _answer)
    door.open()
    yield door
    door.close()


def test_an_agent_asks_and_is_answered(door: Door) -> None:
    link = Link(door.file)
    assert link.ask("paint", finish="brick", guids=None) == {
        "tool": "paint",
        "finish": "brick",
    }
    with pytest.raises(AppError, match="it broke"):
        link.ask("break")


def test_without_the_secret_nobody_comes_in(door: Door) -> None:
    port = json.loads(door.file.read_text())["port"]
    request = urllib.request.Request(f"http://127.0.0.1:{port}", b"{}")
    with pytest.raises(urllib.error.HTTPError, match="403"):
        urllib.request.urlopen(request, timeout=5)


@pytest.mark.skipif(sys.platform == "win32", reason="other permissions")
def test_only_the_user_reads_the_secret(door: Door) -> None:
    assert os.stat(door.file).st_mode & 0o077 == 0


def test_the_page_answers_the_right_request() -> None:
    waiting = Waiting()

    def page(name: str) -> None:
        waiting.answer("another", {"result": 1})
        threading.Timer(0.05, waiting.answer, (name, {"result": 2})).start()

    assert waiting.ask(page, 5) == 2
    with pytest.raises(SceneError, match="does not answer"):
        waiting.ask(lambda _: None, 0.05)


def test_the_agent_of_a_chat_never_goes_to_another_app(
    door: Door, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = Door(tmp_path / "doors/2/door.json", lambda *_: "the other")
    other.open()
    try:
        monkeypatch.setenv(place.VARIABLE, str(door.file))
        monkeypatch.setenv("SCENE_VIEWER_DATA", str(tmp_path))
        assert Link().ask("paint") == {"tool": "paint"}
        # without a chat: the last one that was opened
        monkeypatch.delenv(place.VARIABLE)
        os.utime(door.file, (1, 1))
        link = Link()
        assert link.ask("paint") == "the other"
        # and the same one, even when a third is opened
        os.utime(door.file)
        assert link.ask("paint") == "the other"
    finally:
        other.close()


def test_a_closed_chat_opens_no_other_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed = Door(tmp_path / "doors/1/door.json", _answer)
    closed.open()
    where = closed.file.read_text()
    closed.close()
    closed.file.write_text(where)  # as after a crash
    monkeypatch.setenv(place.VARIABLE, str(closed.file))
    monkeypatch.setattr(Link, "_open", lambda _: pytest.fail("it opened an app"))
    with pytest.raises(AppError, match="closed"):
        Link().ask("paint")
    # the next app that opens cleans up
    another = Door(tmp_path / "doors/2/door.json", _answer)
    another.open()
    another.close()
    assert not closed.file.exists()
