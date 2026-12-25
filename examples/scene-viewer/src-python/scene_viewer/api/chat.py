"""The chat: what the user writes goes to an agent, and what it says comes back as it speaks."""

import contextlib
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from urllib.parse import unquote

import anyio
from anyio import to_thread
from anyio.abc import Process
from pydantic import BaseModel
from pytauri.ipc import Headers, JavaScriptChannelId
from pytauri.webview import WebviewWindow
from pytauri_wheel import AppHandle, InvokeException

from scene_viewer.api.scene import data_dir
from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import attachments, talks
from scene_viewer.services.assistants import (
    ASSISTANTS,
    HERE,
    Asked,
    Assistant,
    Message,
    Said,
    Talk,
    environment,
    find,
    workplace,
)
from scene_viewer.services.attachments import Attachment
from scene_viewer.services.probes import Card, Skill
from scene_viewer.services.talks import Kept, Line


class AssistantOut(BaseModel):
    id: str
    name: str
    installed: bool
    login: str  # what to write in a terminal to sign in


class CardIn(BaseModel):
    assistant: str


class ChatIn(BaseModel):
    assistant: str
    text: str
    session: str | None = None  # to go on with a conversation
    model: str | None = None
    skill: Skill | None = None  # that the user asked for
    files: list[str] = []  # that were attached with this message
    channel: JavaScriptChannelId[Said]


class FilesIn(BaseModel):
    paths: list[str]


class LookIn(BaseModel):
    path: str


class TalkIn(BaseModel):
    id: str


_talking: dict[str, Process] = {}
"""One at a time: they all work in the same window."""
_stopped: set[int] = set()


@commands.command()
def chat_assistants() -> list[AssistantOut]:
    return [
        AssistantOut(id=a.id, name=a.name, installed=find(a) is not None, login=a.login)
        for a in ASSISTANTS.values()
    ]


@commands.command()
def chat_card(body: CardIn, app_handle: AppHandle) -> Card:
    """Asked to the agent itself: it takes one or two seconds."""
    assistant, program = _program(body.assistant)
    return assistant.card(program, workplace(_folder(app_handle)))


@commands.command()
async def chat_send(
    body: ChatIn, app_handle: AppHandle, webview_window: WebviewWindow
) -> None:
    """Returns when the agent has finished."""
    if _talking:
        raise InvokeException("an agent is already working")
    assistant, program = await to_thread.run_sync(_program, body.assistant)
    for option in (body.session, body.model):
        if option and option.startswith("-"):
            raise InvokeException("not a name")
    channel = body.channel.channel_on(webview_window.as_ref_webview())
    talk = await to_thread.run_sync(
        _prepare, body, assistant, program, _folder(app_handle)
    )
    with tempfile.TemporaryFile() as complaints:
        process = await anyio.open_process(
            [program, *talk.arguments],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=complaints,
            cwd=talk.folder / HERE,
            env={**environment(), **talk.environment},
            start_new_session=sys.platform
            != "win32",  # to stop it with what it started
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        _talking[assistant.id] = process
        try:
            over = await _converse(process, talk, channel.send_model)
        finally:
            # stopped by the user, or the app closes: it must not go on alone
            with anyio.CancelScope(shield=True):
                await _end(process)
            del _talking[assistant.id]
        if process.pid in _stopped:
            _stopped.discard(process.pid)
        elif not over:
            complaints.seek(0)
            last = complaints.read().decode("utf-8", "replace").strip()[-600:]
            raise InvokeException(last or f"{assistant.name} stopped")


def _prepare(body: ChatIn, assistant: Assistant, program: str, folder: Path) -> Talk:
    # an empty folder of its own: agents read the one they are started in
    workplace(folder)
    listed = folder / attachments.LIST
    try:
        paths = [attachments.allowed(Path(p), listed) for p in body.files]
        files = [attachments.attach(p, listed) for p in paths]
        images = [
            attachments.ready(Path(f.path), folder)
            for f in files
            if f.kind in ("image", "video")
        ]
    except SceneError as e:
        raise InvokeException(str(e)) from None
    text = f"{body.text}\n\n{attachments.told(files)}" if files else body.text
    asked = Asked(
        text=assistant.say(text, not body.session, body.skill),
        session=body.session,
        model=body.model,
        images=images,
    )
    return assistant.talk(program, folder, asked)


async def _converse(process: Process, talk: Talk, tell: Callable[[Said], None]) -> bool:
    """Until the agent says that its turn is over."""
    assert process.stdin

    async def send(message: Message) -> None:
        with contextlib.suppress(anyio.BrokenResourceError, OSError):
            # when it has stopped, it is known by the end of what it says
            assert process.stdin
            await process.stdin.send(json.dumps(message).encode() + b"\n")

    for message in talk.begin():
        await send(message)
    async for line in _lines(process):
        try:
            event = json.loads(line)
        except ValueError:
            continue  # not for us
        if not isinstance(event, dict):
            continue
        for said in talk.hear(event):
            if not isinstance(said, Said):
                await send(said)
            elif said.kind == "end":
                return True
            else:
                tell(said)
    return False


@commands.command()
def chat_attach(body: FilesIn, app_handle: AppHandle) -> list[Attachment]:
    """Files of any type. From now on, agents may read them."""
    listed = _folder(app_handle) / attachments.LIST
    try:
        return [attachments.attach(Path(p), listed) for p in body.paths]
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def chat_look(body: LookIn, app_handle: AppHandle) -> str:
    """A file that was attached, large, as a data: URL."""
    listed = _folder(app_handle) / attachments.LIST
    try:
        return attachments.large(attachments.allowed(Path(body.path), listed))
    except (SceneError, OSError) as e:
        raise InvokeException(str(e)) from None


@commands.command()
def chat_paste(body: bytes, headers: Headers, app_handle: AppHandle) -> Attachment:
    """A file without a path, from the clipboard. It is the body, raw; `x-name`,
    percent-encoded, is its name."""
    given = dict(headers).get(b"x-name", b"pasted.png").decode()
    name = re.sub(r"[^\w .-]+", "_", unquote(given)).strip(" .") or "pasted"
    folder = _folder(app_handle) / "pasted" / secrets.token_hex(4)
    folder.mkdir(parents=True)
    file = folder / name
    file.write_bytes(body)
    try:
        return attachments.attach(file, _folder(app_handle) / attachments.LIST)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def chat_keep(body: Kept, app_handle: AppHandle) -> None:
    talks.keep(_folder(app_handle) / "talks", body)


@commands.command()
def chat_talks(app_handle: AppHandle) -> list[Line]:
    return talks.listed(_folder(app_handle) / "talks")


@commands.command()
def chat_talk(body: TalkIn, app_handle: AppHandle) -> Kept:
    try:
        return talks.read(_folder(app_handle) / "talks", body.id)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def chat_forget(body: TalkIn, app_handle: AppHandle) -> None:
    try:
        talks.forget(_folder(app_handle) / "talks", body.id)
    except SceneError as e:
        raise InvokeException(str(e)) from None


def _folder(app_handle: AppHandle) -> Path:
    return data_dir(app_handle) / "chat"


@commands.command()
async def chat_stop() -> None:
    for process in [*_talking.values()]:
        _stopped.add(process.pid)
        await _end(process)


def _program(name: str) -> tuple[Assistant, str]:
    assistant = ASSISTANTS.get(name)
    if assistant is None:
        raise InvokeException(f"no such agent: {name}")
    program = find(assistant)
    if program is None:
        raise InvokeException(f"{assistant.name} is not installed on this computer")
    return assistant, program


async def _lines(process: Process) -> AsyncIterator[bytes]:
    assert process.stdout
    kept: list[bytes] = []  # a line may hold a picture: it comes in many parts
    async for part in process.stdout:
        first, *others = part.split(b"\n")
        kept.append(first)
        for other in others:
            yield b"".join(kept)
            kept = [other]
    yield b"".join(kept)


async def _end(process: Process) -> None:
    if process.returncode is not None:
        return
    _signal(process, "SIGTERM")
    with anyio.move_on_after(3):
        await process.wait()
        return
    _signal(process, "SIGKILL")
    await process.wait()


def _signal(process: Process, name: str) -> None:
    """To the agent, and to all that it started."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            os.killpg(process.pid, getattr(signal, name))
    except ProcessLookupError:
        pass
