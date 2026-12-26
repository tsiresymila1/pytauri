"""The shapes of an IFC file."""

import math
import os
from pathlib import Path
from typing import Any

import ifcopenshell.geom
import numpy as np
import trimesh
from numpy.typing import NDArray

from scene_viewer.services import (
    checks,
    enclosed,
    ifc_data,
    notes,
    quantities,
    sides,
    solids,
)
from scene_viewer.services.building import Building, Element, Room, Storey
from scene_viewer.services.merged import Merged, Surface, joinery

Z_UP_TO_Y_UP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
NOT_DRAWN = ("OpeningElement", "Space", "Annotation", "Grid", "VirtualElement")


def load(path: Path) -> tuple[trimesh.Scene, Building]:
    model = ifc_data.open_ifc(path)
    storeys = ifc_data.storeys(model)
    elements: list[Element] = []
    places: list[checks.Place] = []
    seen: list[checks.Body] = []
    merged = Merged()
    painted = sides.read(path)
    bodies: list[enclosed.Solid] = []
    openings: list[NDArray] = []
    for shape in _shapes(model):
        entity = model.by_guid(shape.guid)
        kind = ifc_data.kind_of(entity)
        vertices = np.array(shape.geometry.verts).reshape(-1, 3)
        faces = np.array(shape.geometry.faces).reshape(-1, 3)
        if solids.signed_volume(vertices, faces) < 0:
            faces = faces[:, ::-1]  # drawn inside out
        if kind == "OpeningElement":
            openings.append(vertices)
            continue
        if len(faces):
            part = "Stair" if ifc_data.of_a_stair(entity) else kind
            bodies.append(enclosed.Solid(part, vertices, faces))
        if kind == "Space":
            places += _room(entity, vertices, faces)
        if kind in NOT_DRAWN or not len(faces):
            continue
        element = _element(len(elements), entity, kind, vertices, faces)
        elements.append(element)
        surfaces = _surfaces(
            model, shape, element, painted.get(shape.guid), vertices, faces
        )
        for surface, own in surfaces:
            merged.add(surface, vertices[faces[own]] @ Z_UP_TO_Y_UP.T, element.id)
        glass = all(s.look == "glass" for s, _ in surfaces)
        seen.append(checks.Body(element, vertices, faces, glass))

    if not places:
        places = _enclosed(bodies, openings, storeys, notes.read(path))
    order = {s.name: i for i, s in enumerate(storeys)}
    places.sort(key=lambda p: (order.get(p.room.storey, 99), p.room.name))
    project = next(
        iter(model.by_type("IfcBuilding") or model.by_type("IfcProject")), None
    )
    name = ifc_data.label(project) if project else path.stem
    return merged.scene(), Building(
        name=name,
        storeys=storeys,
        elements=elements,
        rooms=[p.room for p in places],
        site=ifc_data.site(model),
        issues=checks.find(seen, places, storeys),
    )


def _shapes(model: Any) -> list[Any]:
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    cores = os.cpu_count() or 1
    shapes = ifcopenshell.geom.iterator(settings, model, cores)
    done = []
    more = shapes.initialize()
    while more:
        done.append(shapes.get())
        more = shapes.next()
    # several cores finish in any order: elements must keep their number from one time to
    # the next, since the .glb in the cache holds those numbers
    return sorted(done, key=lambda shape: shape.id)


def _surfaces(
    model: Any,
    shape: Any,
    element: Element,
    sided: sides.Sided | None,
    vertices: NDArray,
    faces: NDArray,
) -> list[tuple[Surface, NDArray]]:
    """What is seen of an element, and which of its faces have it."""
    if sided and (which := sides.of(sided, vertices, faces)) is not None:
        return [(p.surface, which == i) for i, p in enumerate(sided.paints)]
    materials = np.array(shape.geometry.material_ids)
    found = []
    for i in np.unique(materials):
        style = shape.geometry.materials[int(i)] if i >= 0 else None
        named = ifc_data.name_of_style(model, style.name) if style else None
        surface = _surface(style, named, element)
        if element.kind in ("Window", "Door"):
            surface = joinery(surface)
        found.append((surface, materials == i))
    return found


def _element(
    index: int, entity: Any, kind: str, vertices: NDArray, faces: NDArray
) -> Element:
    is_hole = kind in ("Window", "Door")
    return Element(
        id=index,
        guid=entity.GlobalId,
        name=ifc_data.label(entity),
        kind=kind,
        storey=ifc_data.storey_of(entity),
        material=ifc_data.material_of(entity),
        area=quantities.box_side(vertices)
        if is_hole
        else quantities.area(kind, vertices, faces),
        volume=solids.volume(vertices, faces),
    )


def _room(entity: Any, vertices: NDArray, faces: NDArray) -> list[checks.Place]:
    height = float(np.ptp(vertices[:, 2]))
    space = enclosed.space_of(enclosed.Solid("Space", vertices, faces), height)
    if space is None:  # it has no floor
        return []
    room = Room(
        name=ifc_data.label(entity),
        storey=ifc_data.storey_of(entity),
        area=quantities.area("Space", vertices, faces),
        **(_measures(space) | {"height": height}),
    )
    return [checks.Place(room, space.shape)]


def _measures(space: enclosed.Space) -> dict[str, Any]:
    return {
        "height": space.height,
        "perimeter": space.perimeter,
        "length": space.length,
        "width": space.width,
        "at": space.at,
        "lights": space.lights,
    }


def _enclosed(
    solids: list[enclosed.Solid],
    openings: list[NDArray],
    storeys: list[Storey],
    labels: list[notes.Note],
) -> list[checks.Place]:
    """The file does not list its rooms: those between the walls."""
    floors = [(s.name, s.elevation) for s in storeys]
    written = [
        enclosed.Label(n.text, i, n.x, n.y)
        for n in labels
        for i, (_, floor) in enumerate(floors)
        if abs(floor - n.floor) < enclosed.SAME_LEVEL
    ]
    places: list[checks.Place] = []
    for space in enclosed.spaces(solids, openings, floors, written):
        nameless = sum(
            room.storey == space.storey and room.name[:5] == "Room "
            for room, _ in places
        )
        room = Room(
            name=space.name or f"Room {nameless + 1}",
            storey=space.storey,
            area=space.area,
            outside=space.outside,
            measured=True,
            **_measures(space),
        )
        places.append(checks.Place(room, space.shape))
    return places


def _surface(style: Any, named: str | None, element: Element) -> Surface:
    if style is None:
        return Surface(element.material)
    c = style.diffuse
    clear = style.transparency  # NaN: not in the file
    return Surface(
        name=named or element.material,
        color=(round(c.r(), 3), round(c.g(), 3), round(c.b(), 3)),
        alpha=1.0 if math.isnan(clear) else 1.0 - clear,
    )
