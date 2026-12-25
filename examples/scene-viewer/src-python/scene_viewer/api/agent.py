"""Requests of an agent: designs are made here, the rest is done by the page."""

from pathlib import Path
from typing import Any

from pydantic import BaseModel
from pytauri import Emitter
from pytauri_wheel import AppHandle

from scene_viewer.agent.door import Door, Waiting
from scene_viewer.agent.place import own_door
from scene_viewer.agent.workshop import Workshop
from scene_viewer.api.scene import data_dir
from scene_viewer.registry import commands
from scene_viewer.services import convert

PATIENCE = 7200  # seconds: a long film


class Request(BaseModel):
    id: str
    tool: str
    arguments: dict[str, Any]


class Reply(BaseModel):
    id: str
    result: Any = None
    error: str | None = None


_waiting = Waiting()


@commands.command()
def agent_answer(body: Reply) -> None:
    _waiting.answer(body.id, body.model_dump())


def start(app_handle: AppHandle) -> None:
    workshop = Workshop(data_dir(app_handle) / "designs")

    def page(tool: str, arguments: dict[str, Any]) -> Any:
        def send(name: str) -> None:
            said = Request(id=name, tool=tool, arguments=arguments)
            Emitter.emit(app_handle, "agent", said)

        return _waiting.ask(send, PATIENCE)

    def show(file: Path) -> Any:
        return page("open_file", {"path": str(file)})

    def answer(tool: str, arguments: dict[str, Any]) -> Any:
        if tool == "make_building":
            return show(workshop.make(arguments["design"]))
        if tool == "read_design":
            return workshop.read(page("source", {}))
        if tool == "change_building":
            return show(workshop.change(page("source", {}), arguments["changes"]))
        if tool == "properties":
            groups = convert.properties(Path(page("source", {})), arguments["guid"])
            return {group.name: group.values for group in groups}
        return page(tool, arguments)

    Door(own_door(data_dir(app_handle)), answer).open()
