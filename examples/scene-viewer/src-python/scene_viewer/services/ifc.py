"""The shapes of an IFC file."""

import math
import os
from pathlib import Path
from typing import Any

import ifcopenshell.geom
import numpy as np
import trimesh
from numpy.typing import NDArray

from scene_viewer.services import ifc_data, quantities, solids
from scene_viewer.services.building import Building, Element, Room
from scene_viewer.services.merged import Merged, Surface

Z_UP_TO_Y_UP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
NOT_DRAWN = ("OpeningElement", "Space", "Annotation", "Grid", "VirtualElement")


def load(path: Path) -> tuple[trimesh.Scene, Building]:
    model = ifc_data.open_ifc(path)
    storeys = ifc_data.storeys(model)
    elements: list[Element] = []
    rooms: list[Room] = []
    merged = Merged()
    for shape in _shapes(model):
        entity = model.by_guid(shape.guid)
        kind = ifc_data.kind_of(entity)
        vertices = np.array(shape.geometry.verts).reshape(-1, 3)
        faces = np.array(shape.geometry.faces).reshape(-1, 3)
        if solids.signed_volume(vertices, faces) < 0:
            faces = faces[:, ::-1]  # drawn inside out
        if kind == "Space":
            rooms.append(_room(entity, vertices, faces))
        if kind in NOT_DRAWN or not len(faces):
            continue
        element = _element(len(elements), entity, kind, vertices, faces)
        elements.append(element)
        materials = np.array(shape.geometry.material_ids)
        for i in np.unique(materials):
            style = shape.geometry.materials[int(i)] if i >= 0 else None
            triangles = vertices[faces[materials == i]] @ Z_UP_TO_Y_UP.T
            merged.add(_surface(style, element), triangles, element.id)

    order = {s.name: i for i, s in enumerate(storeys)}
    rooms.sort(key=lambda r: (order.get(r.storey, 99), r.name))
    project = next(
        iter(model.by_type("IfcBuilding") or model.by_type("IfcProject")), None
    )
    name = ifc_data.label(project) if project else path.stem
    return merged.scene(), Building(
        name=name,
        storeys=storeys,
        elements=elements,
        rooms=rooms,
        site=ifc_data.site(model),
    )


def _shapes(model: Any) -> list[Any]:
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    cores = os.cpu_count() or 1
    shapes = ifcopenshell.geom.iterator(
        settings, model, cores, exclude=["IfcOpeningElement"]
    )
    done = []
    more = shapes.initialize()
    while more:
        done.append(shapes.get())
        more = shapes.next()
    # several cores finish in any order: elements must keep their number from one time to
    # the next, since the .glb in the cache holds those numbers
    return sorted(done, key=lambda shape: shape.id)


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


def _room(entity: Any, vertices: NDArray, faces: NDArray) -> Room:
    return Room(
        name=ifc_data.label(entity),
        storey=ifc_data.storey_of(entity),
        area=quantities.area("Space", vertices, faces),
        height=float(np.ptp(vertices[:, 2])),
    )


def _surface(style: Any, element: Element) -> Surface:
    if style is None:
        return Surface(element.material)
    c = style.diffuse
    named = not style.name.startswith("Ifc")
    clear = style.transparency  # NaN: not in the file
    return Surface(
        name=style.name if named else element.material,
        color=(round(c.r(), 3), round(c.g(), 3), round(c.b(), 3)),
        alpha=1.0 if math.isnan(clear) else 1.0 - clear,
    )
