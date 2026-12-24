"""What an IFC file says about a building, besides its shapes."""

import math
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as element_util
import ifcopenshell.util.unit
from pydantic import BaseModel

from scene_viewer.errors import SceneError


class Element(BaseModel):
    id: int  # its place in the list; the vertices of its shape carry it
    guid: str
    name: str
    kind: str  # "Wall", "Window"...
    storey: str
    material: str
    area: float  # m2: one side of a wall, the top of a slab, the opening of a window
    volume: float | None  # m3; None: its shape is not closed


class Storey(BaseModel):
    name: str
    elevation: float  # metres


class Room(BaseModel):
    name: str
    storey: str
    area: float
    height: float


class Site(BaseModel):
    name: str
    latitude: float  # degrees
    longitude: float
    north: float  # degrees from the y axis of the model to the north, clockwise


class Building(BaseModel):
    name: str
    storeys: list[Storey]
    elements: list[Element]
    rooms: list[Room]
    site: Site | None


class PropertyGroup(BaseModel):
    name: str
    values: dict[str, str]


def open_ifc(path: Path) -> Any:
    """The last file stays open: its elements are asked one by one."""
    try:
        return _open(str(path), path.stat().st_mtime_ns)
    except OSError as e:
        raise SceneError(f"cannot read {path.name}: {e}") from None


@lru_cache(maxsize=1)
def _open(path: str, _modified: int) -> Any:
    return ifcopenshell.open(path)


def storeys(model: Any) -> list[Storey]:
    scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    found = [
        Storey(name=label(s), elevation=(s.Elevation or 0) * scale)
        for s in model.by_type("IfcBuildingStorey")
    ]
    return sorted(found, key=lambda s: s.elevation)


def storey_of(element: Any) -> str:
    container = element_util.get_container(element, ifc_class="IfcBuildingStorey")
    if container is None and (parent := element_util.get_aggregate(element)):
        container = parent if parent.is_a("IfcBuildingStorey") else None
    return label(container) if container else "Elsewhere"


def material_of(element: Any) -> str:
    names = dict.fromkeys(m.Name for m in element_util.get_materials(element) if m.Name)
    return ", ".join(names) or "Not given"


def kind_of(element: Any) -> str:
    return element.is_a().removeprefix("Ifc").removesuffix("StandardCase")


def label(entity: Any) -> str:
    """Rooms have a number for a name, and their real name beside it."""
    long_name = entity.LongName if entity.is_a("IfcSpace") else None
    return long_name or entity.Name or kind_of(entity)


def site(model: Any) -> Site | None:
    for place in model.by_type("IfcSite"):
        if place.RefLatitude and place.RefLongitude:
            return Site(
                name=label(place),
                latitude=_degrees(place.RefLatitude),
                longitude=_degrees(place.RefLongitude),
                north=_north(model),
            )
    return None


def properties(path: Path, guid: str) -> list[PropertyGroup]:
    """Everything the file knows about an element, ready to be read."""
    try:
        element = open_ifc(path).by_guid(guid)
    except RuntimeError:
        raise SceneError("this element is not in the file") from None
    return list(_groups(element))


def _groups(element: Any) -> Iterator[PropertyGroup]:
    general = {
        "Type": kind_of(element),
        "GUID": element.GlobalId,
        "Description": element.Description,
        "Tag": getattr(element, "Tag", None),
    }
    yield PropertyGroup(name="General", values=_readable(general))
    for name, values in element_util.get_psets(element).items():
        yield PropertyGroup(name=name, values=_readable(values))


def _readable(values: dict[str, Any]) -> dict[str, str]:
    shown = {}
    for name, value in values.items():
        if value is None or value == "" or name == "id":
            continue
        text = (
            {True: "Yes", False: "No"}[value]
            if isinstance(value, bool)
            else f"{value:.4g}"
            if isinstance(value, float)
            else str(value)
        )
        shown[name] = text
    return shown


def _north(model: Any) -> float:
    for context in model.by_type(
        "IfcGeometricRepresentationContext", include_subtypes=False
    ):
        if context.TrueNorth:
            x, y = context.TrueNorth.DirectionRatios[:2]
            return math.degrees(math.atan2(x, y))
    return 0.0


def _degrees(parts: tuple[int, ...]) -> float:
    """IFC writes 45 degrees 55 minutes 25 seconds, and sometimes millionths."""
    return sum(
        part / size for part, size in zip(parts, (1, 60, 3600, 3.6e9), strict=False)
    )
