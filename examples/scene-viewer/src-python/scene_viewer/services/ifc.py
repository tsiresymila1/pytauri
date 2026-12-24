"""The shapes of an IFC file: one mesh per material, whose vertices say which element they are.

A building has thousands of elements. Drawn one by one they would be slow; merged by
material they are a few draw calls, and the page still selects, hides or colours each one.
"""

import math
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import ifcopenshell.geom
import numpy as np
import trimesh
from numpy.typing import NDArray
from trimesh.visual.material import PBRMaterial

from scene_viewer.services import building, quantities
from scene_viewer.services.building import Building, Element, Room

ELEMENT = "_ELEMENT"  # the attribute of the vertices; three.js calls it `_element`
Z_UP_TO_Y_UP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
NOT_DRAWN = ("OpeningElement", "Space", "Annotation", "Grid", "VirtualElement")
# words in the name of a material: the photo the page puts on it
LOOKS = {
    "glass": r"glass|glaz|verre|vitr",
    "wood": r"wood|oak|larch|timber|pine|bois|ch[eê]ne|m[eé]l[eè]ze|parquet",
    "tiles": r"tile|tuile|slate|ardoise",
    "concrete": r"concrete|b[eé]ton|cement|screed",
    "plaster": r"plaster|gypsum|render|stucco|enduit|pl[aâ]tre",
    "metal": r"alumin|steel|metal|zinc|acier|iron",
}

Mesh = tuple[NDArray[np.float32], int]  # triangles (n, 3, 3), element


def load(path: Path) -> tuple[trimesh.Scene, Building]:
    model = building.open_ifc(path)
    storeys = building.storeys(model)
    elements: list[Element] = []
    rooms: list[Room] = []
    by_material: dict[tuple, list[Mesh]] = defaultdict(list)
    for shape in _shapes(model):
        entity = model.by_guid(shape.guid)
        kind = building.kind_of(entity)
        vertices = np.array(shape.geometry.verts).reshape(-1, 3)
        faces = np.array(shape.geometry.faces).reshape(-1, 3)
        if quantities.signed_volume(vertices, faces) < 0:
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
            by_material[_look(style, element)].append(
                (triangles.astype(np.float32), element.id)
            )

    scene = trimesh.Scene()
    for (look, name, *color), meshes in by_material.items():
        scene.add_geometry(
            _merged(meshes, _material(look, name, color)), geom_name=f"{look}|{name}"
        )
    order = {s.name: i for i, s in enumerate(storeys)}
    rooms.sort(key=lambda r: (order.get(r.storey, 99), r.name))
    project = next(
        iter(model.by_type("IfcBuilding") or model.by_type("IfcProject")), None
    )
    name = building.label(project) if project else path.stem
    return scene, Building(
        name=name,
        storeys=storeys,
        elements=elements,
        rooms=rooms,
        site=building.site(model),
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
        name=building.label(entity),
        kind=kind,
        storey=building.storey_of(entity),
        material=building.material_of(entity),
        area=quantities.box_side(vertices)
        if is_hole
        else quantities.area(kind, vertices, faces),
        volume=quantities.volume(vertices, faces),
    )


def _room(entity: Any, vertices: NDArray, faces: NDArray) -> Room:
    return Room(
        name=building.label(entity),
        storey=building.storey_of(entity),
        area=quantities.area("Space", vertices, faces),
        height=float(np.ptp(vertices[:, 2])),
    )


def _look(style: Any, element: Element) -> tuple:
    """Look, name, red, green, blue, alpha: what makes two surfaces the same material."""
    color, alpha, name = (0.8, 0.8, 0.8), 1.0, element.material
    if style is not None:
        c = style.diffuse
        color = tuple(round(v, 3) for v in (c.r(), c.g(), c.b()))
        name = style.name if not style.name.startswith("Ifc") else name
        if not math.isnan(style.transparency):  # NaN: not in the file
            alpha = 1.0 - style.transparency
    if alpha < 0.9:
        return ("glass", name, *color, alpha)
    look = next(
        (
            look
            for look, words in LOOKS.items()
            if re.search(words, name, re.IGNORECASE)
        ),
        "paint",
    )
    return (look, name, *color, 1.0)


def _merged(meshes: list[Mesh], material: PBRMaterial) -> trimesh.Trimesh:
    vertices = np.concatenate([triangles for triangles, _ in meshes]).reshape(-1, 3)
    owners = np.concatenate(
        [
            np.full(len(triangles) * 3, element, np.float32)
            for triangles, element in meshes
        ]
    )
    faces = np.arange(len(vertices)).reshape(
        -1, 3
    )  # corners are not shared: walls stay flat
    mesh = trimesh.Trimesh(vertices, faces, process=False)
    mesh.vertex_attributes[ELEMENT] = owners
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    return mesh


def _material(look: str, name: str, color: list[float]) -> PBRMaterial:
    return PBRMaterial(
        name=f"{look}|{name}",
        baseColorFactor=[round(255 * v) for v in color],
        alphaMode="BLEND" if color[3] < 1 else "OPAQUE",
        roughnessFactor=0.8,
        metallicFactor=0.0,
    )
