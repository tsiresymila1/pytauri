"""A Datasmith export (`.udatasmith` and its `_Assets` folder) as a building."""

import xml.etree.ElementTree as ET
from collections import Counter
from functools import cache
from pathlib import Path

import numpy as np
import trimesh
from numpy.typing import NDArray

from scene_viewer.errors import SceneError
from scene_viewer.services import datasmith_xml, quantities, solids, udsmesh
from scene_viewer.services.building import Building, Element, PropertyGroup, Storey
from scene_viewer.services.datasmith_xml import DatasmithFile, readable, tag
from scene_viewer.services.merged import Merged

TO_METRES = np.array([0.01, -0.01, 0.01])
"""Unreal has centimetres, and y on the other side."""
Z_UP_TO_Y_UP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
STOREY_WALLS = 0.05  # of the walls start at the same height: that is a floor
STOREY_GAP = 1.5  # metres between two floors, at least
SILL = 0.15  # metres: an element that starts this much under a floor belongs to it


def load(path: Path) -> tuple[trimesh.Scene, Building]:
    file = datasmith_xml.open_file(path)
    read = cache(udsmesh.read)  # columns, doors: many actors use the same mesh
    merged = Merged()
    elements: list[Element] = []
    spans: list[tuple[float, float]] = []  # lowest and highest point of each element
    for actor in file.actors():
        source = file.mesh_file(actor)
        if source is None:
            continue
        if not source.is_file():
            raise SceneError(
                f"{path.name} needs the folder “{source.relative_to(path.parent).parts[0]}” "
                "that was exported with it: put it beside the file"
            )
        shape = read(source)
        triangles = _in_the_world(actor, shape.triangles)
        if not len(triangles):
            continue
        areas: Counter[str] = Counter()
        for slot, (surface, laid) in file.surfaces(actor).items():
            mine = np.array([name == slot for name in shape.slots])[shape.slot]
            if not mine.any():
                continue
            uvs = np.dstack([shape.uvs[mine], np.ones((mine.sum(), 3))]) @ laid
            uvs = uvs[..., :2] * (1, -1) + (0, 1)  # trimesh counts v from the bottom
            merged.add(surface, triangles[mine] @ Z_UP_TO_Y_UP.T, len(elements), uvs)
            areas[surface.name] += _area(triangles[mine])
        elements.append(_element(len(elements), actor, file, triangles, areas))
        spans.append((triangles[..., 2].min(), triangles[..., 2].max()))

    storeys = _storeys(
        [s[0] for e, s in zip(elements, spans, strict=True) if e.kind == "Wall"]
    )
    for element, span in zip(elements, spans, strict=True):
        element.storey = _storey_of(element, span, storeys)
    name = file.project().get("ProjectName") or path.stem
    return merged.scene(), Building(
        name=name, storeys=storeys, elements=elements, rooms=[], site=file.site()
    )


def properties(path: Path, guid: str) -> list[PropertyGroup]:
    file = datasmith_xml.open_file(path)
    actor = next((a for a in file.actors() if a.get("name") == guid), None)
    if actor is None:
        raise SceneError("this element is not in the file")
    facts = file.facts.get(guid, {})
    general = {
        "Type": _kind(actor, facts),
        "ID": facts.get("ID", ""),
        "Layer": actor.get("layer", ""),
        "GUID": facts.get("IFC_Attribute_GlobalId", guid),
    }
    ifc, own = {}, {}
    for name, value in facts.items():
        if name.startswith("IFC_"):
            ifc[readable(name.removeprefix("IFC_").removeprefix("Attribute_"))] = value
        elif name != "ID":
            own[readable(name.removeprefix("CAT_"))] = value
    groups = {"General": general, "IFC": ifc, file.host.capitalize(): own}
    return [
        PropertyGroup(name=name, values={k: v for k, v in values.items() if v})
        for name, values in groups.items()
        if any(values.values())
    ]


def _in_the_world(actor: ET.Element, triangles: NDArray) -> NDArray:
    turn, place = datasmith_xml.placed(actor)
    triangles = (triangles @ turn.T + place) * TO_METRES
    # y on the other side turns the triangles over, and so does a mirrored actor
    return triangles[:, ::-1] if _inside_out(triangles) else triangles


def _inside_out(triangles: NDArray) -> bool:
    corners = triangles.reshape(-1, 3)
    return solids.signed_volume(corners, _faces(triangles)) < 0


def _faces(triangles: NDArray) -> NDArray:
    return np.arange(len(triangles) * 3).reshape(-1, 3)


def _area(triangles: NDArray) -> float:
    a, b, c = triangles.swapaxes(0, 1)
    return float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2)


def _element(
    index: int,
    actor: ET.Element,
    file: DatasmithFile,
    triangles: NDArray,
    areas: Counter[str],
) -> Element:
    guid = actor.get("name", "")
    kind = _kind(actor, file.facts.get(guid, {}))
    vertices, faces = triangles.reshape(-1, 3), _faces(triangles)
    return Element(
        id=index,
        guid=guid,
        name=readable(actor.get("label", "")) or kind,
        kind=kind,
        storey="",  # known once all the walls are read
        material=max(areas, key=areas.__getitem__, default="Not given"),
        area=quantities.box_side(vertices)
        if kind in ("Window", "Door")
        else quantities.area(kind, vertices, faces),
        volume=solids.volume(vertices, faces),
    )


def _kind(actor: ET.Element, facts: dict[str, str]) -> str:
    return (
        facts.get("IFC_Type", "").removeprefix("Ifc") or tag(actor, "Type.") or "Object"
    )


def _storeys(wall_bases: list[float]) -> list[Storey]:
    """The file does not have them: floors are the heights where many walls start."""
    counts = Counter(round(base, 2) for base in wall_bases)
    levels: list[float] = []
    for height, count in counts.most_common():
        apart = all(abs(height - level) >= STOREY_GAP for level in levels)
        if count >= max(1, STOREY_WALLS * len(wall_bases)) and apart:
            levels.append(height)
    return [
        Storey(name=f"Level {level:+.2f} m", elevation=level)
        for level in sorted(levels)
    ]


def _storey_of(
    element: Element, span: tuple[float, float], storeys: list[Storey]
) -> str:
    if not storeys:
        return "Elsewhere"
    low, high = span
    # a slab hangs under its floor; the rest stands on it
    foot = high if element.kind == "Slab" else low
    under = [s for s in storeys if s.elevation <= foot + SILL]
    return (under[-1] if under else storeys[0]).name
