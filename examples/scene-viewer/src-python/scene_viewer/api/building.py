"""Buildings: the properties of an element, the schedule, the sun."""

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field
from pytauri_wheel import InvokeException

from scene_viewer.errors import SceneError
from scene_viewer.registry import commands
from scene_viewer.services import convert, quantities, sun
from scene_viewer.services.building import Building, Element, PropertyGroup


class ElementIn(BaseModel):
    source: str  # the IFC or Datasmith file
    guid: str


class ScheduleIn(BaseModel):
    building: Building
    path: str  # where to write the .csv


class SunIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    day: date


@commands.command()
def element_properties(body: ElementIn) -> list[PropertyGroup]:
    try:
        return convert.properties(Path(body.source), body.guid)
    except SceneError as e:
        raise InvokeException(str(e)) from None


@commands.command()
def schedule_compute(body: list[Element]) -> list[quantities.ScheduleRow]:
    return quantities.schedule(body)


@commands.command()
def schedule_export(body: ScheduleIn) -> str:
    try:
        return str(quantities.write_csv(body.building, Path(body.path)))
    except OSError as e:
        raise InvokeException(f"cannot write the file: {e.strerror}") from None


@commands.command()
def sun_day(body: SunIn) -> sun.SunDay:
    return sun.day(body.latitude, body.day)
