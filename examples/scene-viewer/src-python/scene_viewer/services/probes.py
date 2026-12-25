"""Asked to the agents themselves: is the user signed in, which models and skills are there."""

import base64
import json
import re
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Timer
from typing import Any

from pydantic import BaseModel

PATIENCE = 25  # seconds
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Model(BaseModel):
    id: str
    name: str
    group: str = ""  # who gives it, when there are several
    usual: bool = False


class Skill(BaseModel):
    name: str
    description: str = ""
    path: str = ""  # of its SKILL.md, if the agent tells


class Card(BaseModel):
    signed_in: bool = False
    plan: str = ""
    models: list[Model] = []
    skills: list[Skill] = []


def claude(program: str, folder: Path, env: dict[str, str], options: list[str]) -> Card:
    """`options`: those of the chat, since the skills depend on them."""
    status = _run([program, "auth", "status"], folder, env)
    try:
        signed = json.loads(status).get("loggedIn") is True
    except ValueError:
        signed = False
    asked = {
        "type": "control_request",
        "request_id": "1",
        "request": {"subtype": "initialize"},
    }
    talk = [
        *(program, "-p", "--input-format", "stream-json"),
        *("--output-format", "stream-json", "--verbose", *options),
    ]
    with _talking(talk, folder, env) as (send, heard):
        send(asked)
        for said in heard:
            if said.get("type") == "control_response":
                told = said.get("response", {}).get("response", {})
                break
        else:
            told = {}
    found = told.get("models", [])
    usual = next((m["resolvedModel"] for m in found if m["value"] == "default"), "")
    return Card(
        signed_in=signed,
        plan=(told.get("account") or {}).get("subscriptionType") or "",
        models=[
            Model(
                id=m["resolvedModel"],
                name=m["displayName"],
                usual=m["resolvedModel"] == usual,
            )
            for m in found
            if m["value"] != "default"
        ],
        skills=[
            Skill(name=c["name"], description=c.get("description", ""))
            for c in told.get("commands", [])
            if not c.get("builtin") and not c["name"].startswith("_")
        ],
    )


def codex(program: str, folder: Path, env: dict[str, str]) -> Card:
    answers: dict[int, Any] = {}
    with _talking([program, "app-server"], folder, env) as (send, heard):
        client = {"name": "scene-viewer", "title": "Scene Viewer", "version": "1"}
        send({"id": 1, "method": "initialize", "params": {"clientInfo": client}})
        for said in heard:
            if said.get("id") == 1:
                send({"method": "initialized"})
                send({"id": 2, "method": "model/list", "params": {}})
                send({"id": 3, "method": "account/read", "params": {}})
                folders = {"cwds": [str(folder)]}
                send({"id": 4, "method": "skills/list", "params": folders})
            elif said.get("id") in (2, 3, 4):
                answers[said["id"]] = said.get("result") or {}
                if len(answers) == 3:
                    break
    told = answers.get(3, {})
    account = told.get("account") or {}
    return Card(
        # another provider than OpenAI may need no account
        signed_in=bool(account) or told.get("requiresOpenaiAuth") is False,
        plan=f"ChatGPT {account.get('planType', '')}".strip()
        if account.get("type") == "chatgpt"
        else "API key"
        if account
        else "",
        models=[
            Model(id=m["model"], name=m["displayName"], usual=m.get("isDefault", False))
            for m in answers.get(2, {}).get("data", [])
            if not m.get("hidden")
        ],
        skills=[
            Skill(name=s["name"], description=s["description"], path=s["path"])
            for place in answers.get(4, {}).get("data", [])
            for s in place["skills"]
            if s.get("enabled", True)
        ],
    )


def codex_servers(program: str, env: dict[str, str]) -> list[str]:
    """The MCP servers in the settings of the user."""
    off = [f"features.{name}=false" for name in ("plugins", "apps")]
    options = [part for setting in off for part in ("-c", setting)]
    listed = _run([program, *options, "mcp", "list", "--json"], Path.home(), env)
    try:
        return [server["name"] for server in json.loads(listed)]
    except (ValueError, KeyError, TypeError):
        return []


def opencode(program: str, folder: Path, env: dict[str, str]) -> Card:
    secret = secrets.token_urlsafe(24)
    process = subprocess.Popen(
        [program, "serve", "--port", "0"],
        cwd=folder,
        env={**env, "OPENCODE_SERVER_PASSWORD": secret, "OPENCODE_PASSWORD": secret},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=HIDDEN,
    )
    limit = Timer(PATIENCE, process.kill)
    limit.start()
    try:
        assert process.stdout
        found = (re.search(rb"http://[\w.]+:\d+", line) for line in process.stdout)
        place = next((m[0].decode() for m in found if m), None)
        if place is None:
            return Card()

        def ask(what: str) -> Any:
            word = base64.b64encode(f"opencode:{secret}".encode()).decode()
            request = urllib.request.Request(
                f"{place}/api/{what}", headers={"Authorization": f"Basic {word}"}
            )
            direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with direct.open(request, timeout=PATIENCE) as answer:
                return json.load(answer).get("data")

        # it answers before it has read its settings: the lists grow, then stay the same
        end = time.monotonic() + 10
        seen, calm = None, 0
        while calm < 3 and time.monotonic() < end:
            models, skills, usual = ask("model"), ask("skill"), ask("model/default")
            sizes = (len(models or []), len(skills or []), bool(usual))
            calm = calm + 1 if sizes == seen and models else 0
            seen = sizes
            time.sleep(0.3)
        usual = usual or {}
        accounts = [i["name"] for i in ask("integration") or [] if i.get("connections")]
        names = {p["id"]: p["name"] for p in ask("provider") or []}
        return Card(
            signed_in=bool(models),  # models of this computer need no account
            plan=", ".join(accounts),
            models=[
                Model(
                    id=f"{m['providerID']}/{m['modelID']}",
                    name=m["name"],
                    group=names.get(m["providerID"], m["providerID"]),
                    usual=(m["providerID"], m["modelID"])
                    == (usual.get("providerID"), usual.get("modelID")),
                )
                for m in models or []
                if m.get("capabilities", {}).get("tools", True)  # it has to act
            ],
            skills=[
                Skill(name=s["id"], description=s.get("description") or "")
                for s in skills or []
            ],
        )
    except (OSError, urllib.error.URLError, ValueError, KeyError):
        return Card()
    finally:
        limit.cancel()
        process.kill()
        process.wait()


def _run(arguments: list[str], folder: Path, env: dict[str, str]) -> str:
    try:
        done = subprocess.run(
            arguments,
            cwd=folder,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=PATIENCE,
            check=False,
            creationflags=HIDDEN,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.decode("utf-8", "replace")


@contextmanager
def _talking(
    arguments: list[str], folder: Path, env: dict[str, str]
) -> Iterator[tuple[Callable[[dict[str, Any]], None], Iterable[dict[str, Any]]]]:
    """A program that reads and writes lines of JSON. It never lasts more than PATIENCE."""
    process = subprocess.Popen(
        arguments,
        cwd=folder,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=HIDDEN,
    )
    limit = Timer(PATIENCE, process.kill)
    limit.start()
    assert process.stdin
    assert process.stdout
    into, out = process.stdin, process.stdout

    def send(message: dict[str, Any]) -> None:
        try:
            into.write(json.dumps(message).encode() + b"\n")
            into.flush()
        except OSError:
            pass  # it stopped: nothing more is heard

    def heard() -> Iterator[dict[str, Any]]:
        for line in out:
            try:
                said = json.loads(line)
            except ValueError:
                continue
            if isinstance(said, dict):
                yield said

    try:
        yield send, heard()
    finally:
        limit.cancel()
        process.kill()
        process.wait()
