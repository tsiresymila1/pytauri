"""What a `.udatasmith` file says: ArchiCAD, Revit, Rhino... export it for Unreal and Twinmotion.

It is XML: actors placed in space, the mesh files they use, their materials and what the
architect wrote about them. The shapes are in the `_Assets` folder that comes with it.
"""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from scene_viewer.errors import SceneError
from scene_viewer.services.building import Site
from scene_viewer.services.merged import Surface

NUMBER = re.compile(r"[RGBA]=([-+.\deE]+)")
Matrix = NDArray[np.float64]


class DatasmithFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        root = ET.parse(path).getroot()
        self._root = root
        self.host = root.findtext("Host") or "Datasmith"
        self.meshes = {m.get("name"): m for m in root.iter("StaticMesh")}
        self.materials = {m.get("name"): m for m in root if m.tag.endswith("Material")}
        self.pictures = {t.get("name"): t.get("file") for t in root.iter("Texture")}
        self.facts = {
            (m.get("reference") or "").removeprefix("Actor."): {
                p.get("name", ""): p.get("val", "") for p in m
            }
            for m in root.iter("MetaData")
        }

    def actors(self) -> Iterator[ET.Element]:
        """Those that have a shape. Their place is in the world, even inside another one."""
        for actor in self._root.iter("ActorMesh"):
            if actor.find("mesh") is not None:
                yield actor

    def mesh_file(self, actor: ET.Element) -> Path | None:
        file = self.mesh(actor).find("file")
        return self._asset(file.get("path")) if file is not None else None

    def mesh(self, actor: ET.Element) -> ET.Element:
        name = actor.find("mesh").get("name")
        if name not in self.meshes:
            raise SceneError(f"{self.path.name} is damaged: no mesh {name}")
        return self.meshes[name]

    def surfaces(self, actor: ET.Element) -> dict[str, tuple[Surface, Matrix]]:
        """For each material slot of its mesh: the surface, and how its photo is laid."""
        slots = {
            m.get("id", ""): m.get("name") for m in self.mesh(actor).iter("Material")
        }
        return {slot: self._surface(name) for slot, name in slots.items()}

    def _surface(self, name: str | None) -> tuple[Surface, Matrix]:
        material = self.materials.get(name)
        if material is None:
            return Surface("Not given"), np.eye(3)
        settings = {e.get("Name"): e for e in material.iterfind("Expressions/*")}

        def number(key: str, default: float) -> float:
            found = settings.get(key)
            return (
                float(found.get("constant", default)) if found is not None else default
            )

        def vector(key: str, default: float) -> list[float]:
            found = settings.get(key)
            text = found.get("constant", "") if found is not None else ""
            return [float(v) for v in NUMBER.findall(text)] or [default] * 4

        photo = settings.get("Diffuse_Map")
        file = self.pictures.get(photo.get("PathName")) if photo is not None else None
        picture = self._asset(file) if file else None
        red, green, blue = (_screen(v) for v in vector("Base_Color", 1.0)[:3])
        surface = Surface(
            name=readable(material.get("label", "")).removesuffix(
                " DS"
            ),  # double sided
            color=(red, green, blue),
            alpha=number("Opacity", 1.0),
            picture=picture if picture and picture.is_file() else None,
        )
        laid = _laid(
            vector("UV_Tiling", 1.0),
            vector("UV_Offset", 0.0),
            number("W_Rotation", 0.0),
        )
        return surface, laid

    def project(self) -> dict[str, str]:
        return next((f for f in self.facts.values() if "ProjectName" in f), {})

    def site(self) -> Site | None:
        project = self.project()
        if "Latitude" not in project or "Longitude" not in project:
            return None
        # ArchiCAD: radians from the x axis, the other way round
        north = 90 - np.degrees(float(project.get("North", np.pi / 2)))
        return Site(
            name=project.get("City") or "Project",
            latitude=float(project["Latitude"]),
            longitude=float(project["Longitude"]),
            north=round(float(north), 4) + 0.0,
        )

    def _asset(self, relative: str | None) -> Path | None:
        # written on Windows, read on a Mac
        return self.path.parent / relative.replace("\\", "/") if relative else None


def open_file(path: Path) -> DatasmithFile:
    """The last file stays open: its elements are asked one by one."""
    try:
        return _open(path, path.stat().st_mtime_ns)
    except (OSError, ET.ParseError) as e:
        raise SceneError(f"cannot read {path.name}: {e}") from None


@lru_cache(maxsize=1)
def _open(path: Path, _modified: int) -> DatasmithFile:
    return DatasmithFile(path)


def placed(actor: ET.Element) -> tuple[Matrix, Matrix]:
    """Turn and size as a matrix, then where to put it (centimetres)."""
    place = actor.find("Transform")
    if place is None:
        return np.eye(3), np.zeros(3)

    def values(*names: str) -> Matrix:
        return np.array([float(place.get(name, 0)) for name in names])

    x, y, z, w = values("qx", "qy", "qz", "qw")
    turn = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    return turn * values("sx", "sy", "sz"), values("tx", "ty", "tz")


def tag(actor: ET.Element, prefix: str) -> str:
    """ArchiCAD writes "Archicad.Element.Type.Wall": `tag(actor, "Type.")` is "Wall"."""
    tags = (t.get("value", "") for t in actor.findall("tag"))
    return next((t.split(prefix, 1)[1] for t in tags if prefix in t), "")


def readable(label: str) -> str:
    """The export puts `_` for a space: "Wood_-_Pine"."""
    return " ".join(label.replace("_", " ").split())


def _laid(tiling: list[float], offset: list[float], turns: float) -> Matrix:
    """From the coordinates of the mesh to those of the photo: (u, v, 1) times this."""
    cos, sin = np.cos(turns * 2 * np.pi), np.sin(turns * 2 * np.pi)
    size = np.array([[tiling[0], 0, 0], [0, tiling[1], 0], [offset[0], offset[1], 1]])
    return size @ np.array([[cos, sin, 0], [-sin, cos, 0], [0, 0, 1]])


def _screen(linear: float) -> float:
    """Unreal writes linear colours; the rest of the app has those of a screen (sRGB)."""
    curve = (
        12.92 * linear if linear < 0.0031308 else 1.055 * linear ** (1 / 2.4) - 0.055
    )
    return round(min(max(curve, 0.0), 1.0), 3)
