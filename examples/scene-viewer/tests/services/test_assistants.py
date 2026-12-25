"""What each agent says, as it was recorded from the real ones, and how it is started."""

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from scene_viewer.services.assistants import (
    ASSISTANTS,
    Asked,
    ClaudeTalk,
    CodexTalk,
    OpenCodeTalk,
    Said,
    Talk,
    environment,
)
from scene_viewer.services.probes import Skill

PICTURE = [
    {"type": "text", "text": "Seen from south"},
    {"type": "image", "data": "AAAA", "mimeType": "image/png"},
]


def _streamed(event: dict[str, Any]) -> dict[str, Any]:
    return {"type": "stream_event", "event": event}


TOOL = {"type": "tool_use", "id": "t1", "name": "mcp__scene-viewer__picture"}
SOURCE = {"type": "base64", "data": "AAAA", "media_type": "image/png"}
CLAUDE = [
    {"type": "system", "subtype": "init", "session_id": "s1", "tools": []},
    _streamed({"type": "message_start", "message": {}}),
    _streamed({"delta": {"type": "thinking_delta", "thinking": "Hm"}}),
    _streamed({"content_block": {"type": "text", "text": ""}}),
    _streamed({"delta": {"type": "text_delta", "text": "Two "}}),
    _streamed({"delta": {"type": "text_delta", "text": "storeys"}}),
    _streamed({"content_block": TOOL}),
    # the whole message again: its text was already said
    {
        "type": "assistant",
        "message": {
            "content": [
                {"type": "text", "text": "Two storeys"},
                {**TOOL, "input": {"view": "south"}},
            ]
        },
    },
    {
        "type": "user",
        "message": {
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "t1",
                    "content": [PICTURE[0], {"type": "image", "source": SOURCE}],
                }
            ]
        },
    },
    {"type": "result", "is_error": True, "result": "Too long"},
]


def _item(method: str, **item: Any) -> dict[str, Any]:
    return {"method": f"item/{method}", "params": {"item": item}}


CODEX = [
    {"id": 1, "result": {}},
    {"id": 2, "result": {"thread": {"id": "s1"}}},
    {"id": 3, "result": {}},
    {"method": "item/reasoning/summaryTextDelta", "params": {"delta": "Hm"}},
    _item("started", type="agentMessage", id="m1", text=""),
    {"method": "item/agentMessage/delta", "params": {"delta": "Two "}},
    {"method": "item/agentMessage/delta", "params": {"delta": "storeys"}},
    _item("completed", type="agentMessage", id="m1", text="Two storeys"),
    _item(
        "started",
        type="mcpToolCall",
        id="t1",
        tool="picture",
        arguments={"view": "south"},
    ),
    _item(
        "completed",
        type="mcpToolCall",
        id="t1",
        tool="picture",
        status="completed",
        result={"content": PICTURE},
        error=None,
    ),
    {
        "method": "turn/completed",
        "params": {"turn": {"status": "failed", "error": {"message": "Too long"}}},
    },
]


def _update(kind: str, **update: Any) -> dict[str, Any]:
    return {
        "method": "session/update",
        "params": {"update": {"sessionUpdate": kind, **update}},
    }


OPENCODE = [
    {"id": 1, "result": {}},
    {"id": 2, "result": {"sessionId": "s1"}},
    {"id": 3, "result": {}},
    _update("agent_thought_chunk", content={"type": "text", "text": "Hm"}),
    _update("agent_message_chunk", messageId="m1", content={"text": "Two "}),
    _update("agent_message_chunk", messageId="m1", content={"text": "storeys"}),
    _update("tool_call", toolCallId="t1", name="scene-viewer_picture", rawInput={}),
    _update(
        "tool_call_update",
        toolCallId="t1",
        status="in_progress",
        rawInput={"view": "south"},
    ),
    _update(
        "tool_call_update",
        toolCallId="t1",
        status="completed",
        content=[{"type": "content", "content": part} for part in PICTURE],
    ),
    {"id": 4, "error": {"code": 1, "message": "no", "data": {"message": "Too long"}}},
]
TALKS = {
    "claude": (ClaudeTalk, CLAUDE),
    "codex": (CodexTalk, CODEX),
    "opencode": (OpenCodeTalk, OPENCODE),
}


def _heard(talk: Talk, events: list[dict[str, Any]]) -> tuple[list[Said], list[Any]]:
    said, sent = [], [*talk.begin()]
    for event in events:
        for answer in talk.hear(event):
            (said if isinstance(answer, Said) else sent).append(answer)
    return said, sent


@pytest.mark.parametrize("name", TALKS)
def test_all_say_the_same(name: str, tmp_path: Path) -> None:
    kind, events = TALKS[name]
    asked = Asked(text="How many storeys?", model="m1")
    said, _ = _heard(kind(tmp_path, asked), events)

    def of(*kinds: str) -> str:
        return "".join(s.text for s in said if s.kind in kinds)

    assert of("session") == "s1"
    assert of("think") == "Hm"
    assert of("begin", "text") == "Two storeys"
    tools = [s for s in said if s.kind == "tool"]
    assert {t.id for t in tools} == {"t1"}
    assert tools[0].text == "picture"
    assert tools[-1].arguments == {"view": "south"}
    (done,) = [s for s in said if s.kind == "done"]
    assert (done.id, done.text, done.failed) == ("t1", "Seen from south", False)
    assert done.images == ["data:image/png;base64,AAAA"]
    assert of("error") == "Too long"
    assert said[-1].kind == "end"


@pytest.mark.parametrize("name", TALKS)
def test_the_question_its_picture_and_the_conversation(
    name: str, tmp_path: Path
) -> None:
    picture = tmp_path / "a.jpg"
    picture.write_bytes(b"\xff\xd8")
    kind, events = TALKS[name]
    asked = Asked(text="Why?", session="s1", model="m1", images=[picture])
    talk = kind(tmp_path, asked)
    _, sent = _heard(talk, events)
    everything = json.dumps([*talk.arguments, *sent])
    for wanted in ("Why?", "s1", "m1"):
        assert wanted in everything
    assert json.dumps(str(picture)) in everything or "/9g=" in everything


@pytest.mark.parametrize("talk", [CodexTalk, OpenCodeTalk])
def test_what_an_agent_asks_is_refused(talk: type[Talk], tmp_path: Path) -> None:
    asked = {"id": 9, "method": "session/request_permission", "params": {}}
    (answer,) = talk(tmp_path, Asked(text="a")).hear(asked)
    assert isinstance(answer, dict)
    assert answer["id"] == 9
    assert "error" in answer or answer["result"]["outcome"]["outcome"] == "cancelled"


def test_only_the_tools_of_the_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = Asked(text="a")
    claude = [*ClaudeTalk(tmp_path, asked).arguments]
    assert claude[claude.index("--tools") + 1] == "Skill"
    assert "disableAllHooks" in claude[claude.index("--settings") + 1]
    assert "--strict-mcp-config" in claude
    monkeypatch.setattr(CodexTalk, "others", ["stripe"])
    codex = CodexTalk(tmp_path, asked).arguments
    assert {
        "features.shell_tool=false",
        "features.hooks=false",
        "mcp_servers.stripe.enabled=false",
    } <= set(codex)
    environment = OpenCodeTalk(tmp_path, asked).environment
    config = json.loads(Path(environment["OPENCODE_CONFIG"]).read_text("utf-8"))
    assert config["permission"] == {
        "*": "deny",
        "skill": "allow",
        "scene-viewer_*": "allow",
    }


def test_a_skill_that_the_user_chose() -> None:
    skill = Skill(name="plans", path="/skills/plans/SKILL.md")
    said = {n: a.say("a house", False, skill) for n, a in ASSISTANTS.items()}
    assert said["claude"] == "/plans a house"
    assert "/skills/plans/SKILL.md" in said["codex"]
    assert '"plans"' in said["opencode"]
    assert all(text.endswith("a house") for text in said.values())


@pytest.mark.skipif(sys.platform == "win32", reason="the PATH is the same everywhere")
def test_the_path_of_the_shell_of_the_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shell = tmp_path / "shell"  # as if a profile added a folder
    shell.write_text('#!/bin/sh\nPATH="/of/the user:$PATH"\neval "$2"\n', "utf-8")
    shell.chmod(0o755)
    monkeypatch.setenv("SHELL", str(shell))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    environment.cache_clear()
    try:
        assert environment()["PATH"] == "/of/the user:/usr/bin:/bin"
    finally:
        environment.cache_clear()
