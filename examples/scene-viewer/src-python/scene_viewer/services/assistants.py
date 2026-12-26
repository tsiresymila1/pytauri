"""The AI agents that are installed on this computer: how to start each one, and what it says.

They are programs of the user, with the account, the models and the skills of the user. Whatever
the agent, the same is understood by the page. Each one gets the tools and the skill of this app
for the time of the chat, without any change to its settings, and nothing else: no terminal, no
files but those that are attached, none of the other MCP servers of the user.

Each one is spoken to in its own protocol, line by line, since it is the only way to hear it as
it speaks: `stream-json` for Claude, `app-server` for Codex, the Agent Client Protocol for
OpenCode.
"""

import base64
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator, Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from scene_viewer.agent import place
from scene_viewer.services import attachments, probes
from scene_viewer.services.probes import Card, Skill

SERVER = "scene-viewer"
HERE = "here"
JPEG = "image/jpeg"
MOST = 4000  # letters of what a tool gave back: enough to see what it was
SKILL = Path(__file__).parents[1] / "skill"
LONG = 7200  # seconds: a film
GUIDE = """\
You are the assistant in the chat of Scene Viewer, a desktop app for architects. The user has \
the 3D view under their eyes. Do what they ask with the scene-viewer tools, the only ones you \
have, and look at the result with `picture` before you say it is done: they see in the chat the \
pictures that you take and the films that you make. When a picture or a video shows \
the result that they want, first say what you see in it, part by part, and compare it with \
`picture` from the same side: it may be their own building with its first colours, that \
`paint` with "original" brings back. If a request is only a question, only answer. Use the skill \
`scene-viewer` before you make, furnish or present a building. The files of a skill are read \
with `read_skill`, and those that the user attaches with `read_attachment`; what a skill asks \
from other tools than yours cannot be done here: say so. Write in the language of the user, \
briefly, in simple Markdown."""


class Said(BaseModel):
    kind: Literal[
        "session", "begin", "text", "think", "tool", "done", "notice", "error", "end"
    ]
    """`begin`: another paragraph; `text`: the rest of it. `tool`: it is used, and said again
    once its arguments are known; `done`: what it gave back. `end`: its turn is over."""
    text: str = ""
    id: str = ""  # of the use of a tool
    arguments: dict[str, Any] | None = None
    images: list[str] = []  # as data: URLs
    failed: bool = False


class Asked(BaseModel):
    """What the user sends, ready for any agent."""

    text: str
    session: str | None = None
    model: str | None = None
    images: list[Path] = []  # JPEG files


Message = dict[str, Any]


class Talk:
    """One turn: how to start the agent, what to send to it, what it says."""

    arguments: Sequence[str]
    environment: Mapping[str, str] = {}

    def __init__(self, folder: Path, asked: Asked) -> None:
        self.folder, self.asked = folder, asked
        self.prepare()

    def prepare(self) -> None:
        raise NotImplementedError

    def begin(self) -> Iterator[Message]:
        raise NotImplementedError

    def hear(self, said: Message) -> Iterator[Said | Message]:
        """What a line says to the page, and what must be answered to the agent."""
        raise NotImplementedError


class ClaudeTalk(Talk):
    # the skills come with the settings of the user, but neither the hooks nor the commands
    # that a skill would run
    SETTINGS = '{"disableAllHooks":true,"disableSkillShellExecution":true}'
    OPTIONS = (
        *("--setting-sources", "user,project", "--settings", SETTINGS),
        *("--tools", "Skill", "--permission-mode", "default"),
    )

    def prepare(self) -> None:
        command, *arguments = server_command()
        server = {
            "command": command,
            "args": arguments,
            "env": server_environment(self.folder),
            "alwaysLoad": True,  # it waits for the tools before it speaks
        }
        config = _write(
            _settings(self.folder) / "claude.json", {"mcpServers": {SERVER: server}}
        )
        session, model = self.asked.session, self.asked.model
        self.arguments = [
            *("-p", "--input-format", "stream-json"),
            *("--output-format", "stream-json", "--verbose"),
            "--include-partial-messages",
            *("--mcp-config", str(config), "--strict-mcp-config"),
            *self.OPTIONS,
            *("--allowedTools", f"mcp__{SERVER}", "Skill"),
            *("--append-system-prompt", GUIDE),
            *(("--resume", session) if session else ()),
            *(("--model", model) if model else ()),
        ]

    environment: Mapping[str, str] = {
        "MCP_TIMEOUT": "60000",
        "MCP_CONNECT_TIMEOUT_MS": "60000",
        "MCP_CONNECTION_NONBLOCKING": "0",
    }

    def begin(self) -> Iterator[Message]:
        content: list[Message] = [{"type": "text", "text": self.asked.text}]
        for image in self.asked.images:
            source = {"type": "base64", "media_type": JPEG, "data": _encoded(image)}
            content.append({"type": "image", "source": source})
        yield {"type": "user", "message": {"role": "user", "content": content}}

    def hear(self, said: Message) -> Iterator[Said | Message]:  # noqa: C901, PLR0912 - one case for each thing it says
        match said:
            case {"type": "system", "subtype": "init", "session_id": str(session)}:
                yield Said(kind="session", text=session)
            case {"type": "stream_event", "event": {"content_block": dict(block)}}:
                if block.get("type") == "text":
                    yield Said(kind="begin")
                elif block.get("type") == "tool_use":
                    yield self._tool(block)
            case {"type": "stream_event", "event": {"delta": dict(delta)}}:
                if text := delta.get("text"):
                    yield Said(kind="text", text=text)
                elif text := delta.get("thinking"):
                    yield Said(kind="think", text=text)
            case {"type": "assistant", "message": {"content": list(blocks)}}:
                for block in blocks:
                    if block.get("type") == "tool_use":
                        yield self._tool(block, block.get("input"))
            case {"type": "user", "message": {"content": list(blocks)}}:
                for block in blocks:
                    if block.get("type") == "tool_result":
                        given = block.get("content") or []
                        if isinstance(given, str):
                            given = [{"type": "text", "text": given}]
                        failed = block.get("is_error") is True
                        yield _done(block.get("tool_use_id", ""), given, failed)
            case {"type": "result"}:
                if said.get("is_error"):
                    text = said.get("result") or said.get("subtype", "")
                    yield Said(kind="error", text=str(text))
                yield Said(kind="end")

    @staticmethod
    def _tool(block: Message, arguments: Message | None = None) -> Said:
        name = block.get("name", "").removeprefix(f"mcp__{SERVER}__")
        return Said(kind="tool", id=block.get("id", ""), text=name, arguments=arguments)


class CodexTalk(Talk):
    OFF = (
        *("shell_tool", "unified_exec", "apps", "plugins", "remote_plugin", "hooks"),
        *("browser_use", "browser_use_external", "in_app_browser", "computer_use"),
        *("multi_agent", "image_generation"),
    )
    others: Sequence[str] = ()
    """The MCP servers in the settings of the user: not for this chat."""

    def prepare(self) -> None:
        command, *arguments = server_command()
        server = f"mcp_servers.{SERVER}"
        settings = {
            **{f"features.{name}": "false" for name in self.OFF},
            **{f"mcp_servers.{n}.enabled": "false" for n in self.others if n != SERVER},
            "web_search": _toml("disabled"),
            f"{server}.command": _toml(command),
            f"{server}.args": f"[{','.join(map(_toml, arguments))}]",
            f"{server}.default_tools_approval_mode": _toml("approve"),
            f"{server}.startup_timeout_sec": "60",
            f"{server}.tool_timeout_sec": str(LONG),
            **{
                f"{server}.env.{k}": _toml(v)
                for k, v in server_environment(self.folder).items()
            },
        }
        self.arguments = [
            *(part for k, v in settings.items() for part in ("-c", f"{k}={v}")),
            "app-server",
        ]

    def begin(self) -> Iterator[Message]:
        client = {"name": SERVER, "title": "Scene Viewer", "version": "1"}
        yield {"id": 1, "method": "initialize", "params": {"clientInfo": client}}

    def hear(self, said: Message) -> Iterator[Said | Message]:  # noqa: C901, PLR0912 - one case for each thing it says
        match said:
            case {"id": 1, "result": _}:
                yield {"method": "initialized"}
                yield self._thread()
            case {"id": 2, "result": {"thread": {"id": str(thread)}}}:
                yield Said(kind="session", text=thread)
                images = [
                    {"type": "localImage", "path": str(i)} for i in self.asked.images
                ]
                content = [{"type": "text", "text": self.asked.text}, *images]
                turn = {"threadId": thread, "input": content}
                yield {"id": 3, "method": "turn/start", "params": turn}
            case {"id": 1 | 2 | 3, "error": error}:
                yield Said(kind="error", text=_message(error))
                yield Said(kind="end")
            case {"id": number, "method": str()}:  # it asks for something: no
                error = {"code": -32601, "message": "not here"}
                yield {"id": number, "error": error}
            case {"method": "item/started", "params": {"item": dict(item)}}:
                if item.get("type") == "agentMessage":
                    yield Said(kind="begin", text=item.get("text", ""))
                elif item.get("type") == "mcpToolCall":
                    yield Said(
                        kind="tool",
                        id=item["id"],
                        text=item["tool"],
                        arguments=item.get("arguments"),
                    )
            case {"method": "item/agentMessage/delta", "params": {"delta": str(text)}}:
                yield Said(kind="text", text=text)
            case {
                "method": "item/reasoning/summaryTextDelta"
                | "item/reasoning/textDelta",
                "params": {"delta": str(text)},
            }:
                yield Said(kind="think", text=text)
            case {
                "method": "item/completed",
                "params": {"item": {"type": "mcpToolCall", **item}},
            }:
                given = (item.get("result") or {}).get("content") or []
                if error := item.get("error"):
                    given = [{"type": "text", "text": _message(error)}]
                failed = item.get("status") == "failed"
                yield _done(str(item.get("id", "")), given, failed)
            case {"method": "error", "params": {"error": error, "willRetry": True}}:
                yield Said(kind="notice", text=_message(error))
            case {"method": "turn/completed", "params": {"turn": dict(turn)}}:
                if turn.get("status") == "failed":
                    yield Said(kind="error", text=_message(turn.get("error")))
                yield Said(kind="end")

    def _thread(self) -> Message:
        params: Message = {
            "cwd": str(self.folder / HERE),
            "approvalPolicy": "never",
            "sandbox": "read-only",
        }
        if self.asked.model:
            params["model"] = self.asked.model
        if self.asked.session:
            params["threadId"] = self.asked.session
        method = "thread/resume" if self.asked.session else "thread/start"
        return {"id": 2, "method": method, "params": params}


class OpenCodeTalk(Talk):
    arguments = ("acp",)

    def prepare(self) -> None:
        self.session = self.asked.session or ""
        self.message = ""
        server = {
            "type": "local",
            "command": server_command(),
            "environment": server_environment(self.folder),
            "enabled": True,
            "timeout": LONG * 1000,
        }
        config = {
            "mcp": {SERVER: server},
            "permission": {"*": "deny", "skill": "allow", f"{SERVER}_*": "allow"},
        }
        file = _write(_settings(self.folder) / "opencode.json", config)
        self.environment = {"OPENCODE_CONFIG": str(file)}

    def begin(self) -> Iterator[Message]:
        yield self._ask(1, "initialize", protocolVersion=1, clientCapabilities={})

    def hear(self, said: Message) -> Iterator[Said | Message]:  # noqa: C901 - one case for each thing it says
        match said:
            case {"id": 1, "result": _}:
                where: Message = {"cwd": str(self.folder / HERE), "mcpServers": []}
                if self.session:
                    where["sessionId"] = self.session
                method = "session/resume" if self.session else "session/new"
                yield self._ask(2, method, **where)
            case {"id": 2, "result": dict(result)}:
                self.session = result.get("sessionId") or self.session
                yield Said(kind="session", text=self.session)
                if self.asked.model:
                    choice = {"configId": "model", "value": self.asked.model}
                    yield self._ask(
                        3, "session/set_config_option", sessionId=self.session, **choice
                    )
                else:
                    yield self._prompt()
            case {"id": 3, "result": _}:
                yield self._prompt()
            case {"id": 4, "result": _}:
                yield Said(kind="end")
            case {"id": 1 | 2 | 3 | 4, "error": error}:
                yield Said(kind="error", text=_message(error))
                yield Said(kind="end")
            case {"id": number, "method": "session/request_permission"}:
                refused = {"outcome": {"outcome": "cancelled"}}
                yield {"jsonrpc": "2.0", "id": number, "result": refused}
            case {"id": number, "method": str()}:
                error = {"code": -32601, "message": "not here"}
                yield {"jsonrpc": "2.0", "id": number, "error": error}
            case {"method": "session/update", "params": {"update": dict(update)}}:
                yield from self._update(update)

    def _update(self, update: Message) -> Iterator[Said]:
        kind = update.get("sessionUpdate")
        if kind in ("agent_message_chunk", "agent_thought_chunk"):
            text = (update.get("content") or {}).get("text", "")
            if kind == "agent_thought_chunk":
                yield Said(kind="think", text=text)
                return
            message = update.get("messageId") or self.message or "first"
            another = message != self.message
            self.message = message
            yield Said(kind="begin" if another else "text", text=text)
        elif kind == "tool_call":
            name = str(update.get("name") or update.get("title") or "")
            yield Said(
                kind="tool",
                id=update.get("toolCallId", ""),
                text=name.removeprefix(f"{SERVER}_"),
                arguments=update.get("rawInput") or None,
            )
            self.message = ""  # what it says next is another paragraph
        elif kind == "tool_call_update":
            number = update.get("toolCallId", "")
            if update.get("status") in ("completed", "failed"):
                given = [c.get("content") or {} for c in update.get("content") or []]
                yield _done(number, given, update["status"] == "failed")
            elif update.get("rawInput"):
                yield Said(kind="tool", id=number, arguments=update["rawInput"])
        elif retry := (update.get("_meta") or {}).get("opencode/retry"):
            yield Said(kind="notice", text=_message(retry.get("error")))

    def _prompt(self) -> Message:
        images = [
            {"type": "image", "mimeType": JPEG, "data": _encoded(i)}
            for i in self.asked.images
        ]
        content = [{"type": "text", "text": self.asked.text}, *images]
        return self._ask(4, "session/prompt", sessionId=self.session, prompt=content)

    @staticmethod
    def _ask(number: int, method: str, **params: Any) -> Message:
        return {"jsonrpc": "2.0", "id": number, "method": method, "params": params}


class Assistant:
    id: str
    name: str
    login: str
    """What to write in a terminal to sign in."""

    def card(self, program: str, folder: Path) -> Card:
        """The account, the models and the skills, `folder` being where it is started."""
        raise NotImplementedError

    def talk(self, program: str, folder: Path, asked: Asked) -> Talk:
        raise NotImplementedError

    def say(self, text: str, first: bool, skill: Skill | None) -> str:
        """What it is given to read, for what the user wrote."""
        if skill:
            text = f"{self.use(skill)}\n\n{text}"
        return f"{GUIDE}\n\n{text}" if first else text

    def use(self, skill: Skill) -> str:
        return f'Load the skill "{skill.name}" and follow it.'


class Claude(Assistant):
    id, name, login = "claude", "Claude", "claude auth login"

    def card(self, program: str, folder: Path) -> Card:
        options = ["--strict-mcp-config", *ClaudeTalk.OPTIONS]
        return probes.claude(program, folder, environment(), options)

    def talk(self, program: str, folder: Path, asked: Asked) -> Talk:  # noqa: ARG002
        return ClaudeTalk(folder, asked)

    def say(self, text: str, first: bool, skill: Skill | None) -> str:  # noqa: ARG002
        return f"/{skill.name} {text}" if skill else text


class Codex(Assistant):
    id, name, login = "codex", "Codex", "codex login"

    def card(self, program: str, folder: Path) -> Card:
        return probes.codex(program, folder, environment())

    def talk(self, program: str, folder: Path, asked: Asked) -> Talk:
        CodexTalk.others = probes.codex_servers(program, environment())
        return CodexTalk(folder, asked)

    def use(self, skill: Skill) -> str:
        # it would open the file with the terminal, that it does not have
        return (
            f'Use the skill "{skill.name}": `read_skill` {skill.path}, and follow it.'
        )


class OpenCode(Assistant):
    id, name, login = "opencode", "OpenCode", "opencode auth login"

    def card(self, program: str, folder: Path) -> Card:
        return probes.opencode(program, folder, environment())

    def talk(self, program: str, folder: Path, asked: Asked) -> Talk:  # noqa: ARG002
        return OpenCodeTalk(folder, asked)


def _done(number: str, given: list[Message], failed: bool) -> Said:
    """`given`: MCP content, or that of Claude, where a picture has a `source`."""
    texts, images = [], []
    for part in given:
        if part.get("type") == "text":
            text = str(part.get("text", ""))
            if not text.startswith("[Image: source:"):  # Claude's own note
                texts.append(text)
        elif part.get("type") == "image":
            source = part.get("source") or part
            kind = source.get("media_type") or source.get("mimeType") or JPEG
            images.append(f"data:{kind};base64,{source.get('data', '')}")
    text = "\n".join(texts)[:MOST]
    return Said(kind="done", id=number, text=text, images=images, failed=failed)


def _message(error: Any) -> str:
    """The words in an error, wherever they are."""
    if isinstance(error, dict):
        data = error.get("data")
        inside = data.get("message") if isinstance(data, dict) else None
        return str(inside or error.get("message") or error)
    return str(error or "it stopped")


def _encoded(file: Path) -> str:
    return base64.b64encode(file.read_bytes()).decode()


ASSISTANTS: dict[str, Assistant] = {a.id: a for a in (Claude(), Codex(), OpenCode())}


def find(assistant: Assistant) -> str | None:
    """Its program, if it is installed."""
    return shutil.which(assistant.id, path=environment().get("PATH"))


@lru_cache(maxsize=1)
def environment() -> dict[str, str]:
    """An app that is opened by a click does not have the PATH of the terminal, where
    these programs are: the shell of the user is asked for it."""
    own = dict(os.environ)
    if sys.platform == "win32":
        return own
    mark = "__PATH__"
    try:
        done = subprocess.run(
            [own.get("SHELL", "/bin/sh"), "-ilc", f'echo {mark}"$PATH"{mark}'],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=10,
            check=False,
            start_new_session=True,  # an interactive shell would take the terminal
        )
        said = done.stdout.decode("utf-8", "replace").split(mark)
    except (OSError, subprocess.TimeoutExpired):
        said = []
    theirs = said[1] if len(said) > 2 else ""
    parts = f"{theirs}:{own.get('PATH', '')}".split(":")
    own["PATH"] = ":".join(dict.fromkeys(filter(None, parts)))
    return own


def workplace(folder: Path) -> Path:
    """Where agents are started: they find our skill there, and nothing else. Nothing is
    installed in their own settings."""
    here = folder / HERE
    for name in (".agents", ".claude"):  # Codex and OpenCode; Claude
        shutil.copytree(SKILL, here / name / "skills" / SERVER, dirs_exist_ok=True)
    return here


def server_command() -> list[str]:
    return [sys.executable, "-m", "scene_viewer.agent.server"]


def server_environment(folder: Path) -> dict[str, str]:
    """Agents do not give theirs to the servers they start."""
    kept = {k: v for k, v in os.environ.items() if k == "SCENE_VIEWER_DATA"}
    return {
        **kept,
        attachments.VARIABLE: str(folder / attachments.LIST),
        place.VARIABLE: str(place.own_door(folder.parent)),
    }


def _settings(folder: Path) -> Path:
    """Beside the door of this app: another one that is open has its own."""
    return place.own_door(folder.parent).parent


def _write(file: Path, content: dict[str, Any]) -> Path:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(content), "utf-8")
    return file


def _toml(text: str) -> str:
    """Without double quotes when possible: a `.cmd` of Windows would lose them."""
    return json.dumps(text) if "'" in text else f"'{text}'"
