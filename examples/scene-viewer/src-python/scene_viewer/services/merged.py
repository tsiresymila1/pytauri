"""One mesh per material, whose vertices say which element they are.

A building has thousands of elements. Drawn one by one they would be slow; merged by
material they are a few draw calls, and the page still selects, hides or colours each one.
"""

import re
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

import numpy as np
import trimesh
from numpy.typing import NDArray
from PIL import Image
from trimesh.visual.material import PBRMaterial

ELEMENT = "_ELEMENT"  # the attribute of the vertices; three.js calls it `_element`
NO_AREA = 1e-7  # m2: such a triangle faces nowhere, and leaves a black spot
CLEAR = 0.9  # under this opacity, a surface is glass
# words in the name of a material: the photo the page puts on it
LOOKS = {
    "joinery": r"^joinery ",  # see `joinery`
    "paint": r"^paint\b|peinture",  # whatever the name of its colour
    "chrome": r"mirror|miroir|chrome|stainless|inox|polished",
    "metal": r"alumin|steel|metal|zinc|acier|iron|nickel|copper",
    "glass": r"glass|glaz|verre|vitr",
    "brick": r"brick|brique",
    "marble": r"marble|marbre",
    "granite": r"granit",
    "slate": r"slate|ardoise|shingle|bardeau",
    "concrete": r"concrete|b[eé]ton|cement|screed|asphalt|bitum",
    "paving": r"stonework|pavement|paving|pav[ée]|dallage",
    "stone": r"\bstone|pierre",
    "grass": r"\bgrass\b|lawn|pelouse|gazon",
    "parquet": r"parquet",
    "ceramic": r"carrel|ceramic|c[ée]ramique|porcelain|^tiles - ",
    "wood": r"wood|oak|larch|timber|pine|bois|ch[eê]ne|m[eé]l[eè]ze",
    "plaster": r"ceiling|plafond|plaster|gypsum|render|stucco|enduit|pl[aâ]tre",
    "tiles": r"(?<!tex)tile|tuile",
    "fabric": r"carpet|textile|fabric|moquette|tissu",
}


class Surface(NamedTuple):
    """What makes two faces the same material."""

    name: str
    color: tuple[float, float, float] = (0.8, 0.8, 0.8)  # as on a screen (sRGB)
    alpha: float = 1.0
    picture: Path | None = None
    """Its photo, when the file has one: the triangles then come with their `uvs`."""

    @property
    def look(self) -> str:
        if self.alpha < CLEAR:
            return "glass"
        for look, words in LOOKS.items():
            if re.search(words, self.name, re.IGNORECASE):
                return look
        return "paint"


# most programs give a pale colour to wood, since a photo covers it
PALE, GOLDEN = 0.6, (0.74, 0.52, 0.32)
JOINERY = "Joinery "


def joinery(surface: Surface) -> Surface:
    """The wood of a window or of a door: smooth, not boards; and never white."""
    if surface.look != "wood" or surface.picture:
        return surface
    color = GOLDEN if min(surface.color) > PALE else surface.color
    return surface._replace(name=JOINERY + surface.name, color=color)


class Part(NamedTuple):
    triangles: NDArray[np.float32]  # (n, 3, 3)
    uvs: NDArray[np.float32]  # (n, 3, 2)
    element: int


class Merged:
    def __init__(self) -> None:
        self._parts: dict[Surface, list[Part]] = defaultdict(list)

    def add(
        self,
        surface: Surface,
        triangles: NDArray[np.floating],
        element: int,
        uvs: NDArray[np.floating] | None = None,
    ) -> None:
        if uvs is None:
            uvs = np.zeros((len(triangles), 3, 2))
        a, b, c = triangles.swapaxes(0, 1)
        flat = np.linalg.norm(np.cross(b - a, c - a), axis=1) < NO_AREA
        triangles, uvs = triangles[~flat], uvs[~flat]
        if not len(triangles):
            return
        part = Part(triangles.astype(np.float32), uvs.astype(np.float32), element)
        self._parts[surface].append(part)

    def scene(self) -> trimesh.Scene:
        scene = trimesh.Scene()
        for surface, parts in self._parts.items():
            name = f"{surface.look}|{surface.name}"
            scene.add_geometry(_mesh(parts, _material(surface, name)), geom_name=name)
        return scene


def _mesh(parts: list[Part], material: PBRMaterial) -> trimesh.Trimesh:
    vertices = np.concatenate([p.triangles for p in parts]).reshape(-1, 3)
    # corners are not shared: walls stay flat
    faces = np.arange(len(vertices)).reshape(-1, 3)
    mesh = trimesh.Trimesh(vertices, faces, process=False)
    mesh.vertex_attributes[ELEMENT] = np.concatenate(
        [np.full(len(p.triangles) * 3, p.element, np.float32) for p in parts]
    )
    uvs = np.concatenate([p.uvs for p in parts]).reshape(-1, 2)
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=uvs if material.baseColorTexture else None, material=material
    )
    return mesh


def _material(surface: Surface, name: str) -> PBRMaterial:
    glass = surface.look == "glass"
    alpha = surface.alpha if surface.alpha < CLEAR else 1.0
    picture = None
    if surface.picture and not glass:
        with Image.open(surface.picture) as file:
            picture = file.convert("RGB")
    return PBRMaterial(
        name=name,
        baseColorFactor=[round(255 * v) for v in (*surface.color, alpha)],
        baseColorTexture=picture,
        alphaMode="BLEND" if alpha < 1 else "OPAQUE",
        roughnessFactor=0.8,
        metallicFactor=0.0,
    )
