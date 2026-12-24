"""Any mesh file to a .glb ready for the GPU: loaded and simplified by trimesh."""

import hashlib
from pathlib import Path

import trimesh
from pydantic import BaseModel

from scene_viewer.errors import SceneError
from scene_viewer.services import datasmith, ifc, ifc_data
from scene_viewer.services.building import Building, PropertyGroup

FORMATS = ("glb", "gltf", "obj", "stl", "ply", "off", "ifc", "udatasmith")
ARCHICAD = ("pln", "pla", "bpn", "mod", "tpl")
ARCHICAD_HELP = (
    "only ArchiCAD can read {name}: open it there, then File > Save as… and choose "
    "IFC (.ifc) or Datasmith (.udatasmith), and open that file here"
)
CACHE_VERSION = 3
"""To change with what is written in the .glb: older files are then made again."""
MAX_FACES = 300_000
"""Above this, meshes are simplified: a laptop GPU stays smooth."""


class SceneInfo(BaseModel):
    source: str
    path: str  # the .glb
    meshes: int
    faces_before: int
    faces: int
    building: Building | None = None
    """What an IFC or a Datasmith file adds to its shapes."""


def _faces(scene: trimesh.Scene) -> int:
    return sum(len(g.faces) for g in scene.geometry.values() if hasattr(g, "faces"))


def _load(src: Path) -> tuple[trimesh.Scene, Building | None]:
    try:
        if src.suffix.lower() == ".ifc":
            return ifc.load(src)
        if src.suffix.lower() == ".udatasmith":
            return datasmith.load(src)
        return trimesh.load(src, force="scene"), None
    except SceneError:
        raise
    except Exception as e:  # any parser error: a bad file for the user
        raise SceneError(f"cannot read {src.name}: {e}") from None


def to_glb(src: Path, out_dir: Path, max_faces: int = MAX_FACES) -> SceneInfo:
    """Convert `src` into `out_dir/<hash>.glb`; reused while the source is unchanged."""
    suffix = src.suffix.lower().lstrip(".")
    if suffix in ARCHICAD:
        raise SceneError(ARCHICAD_HELP.format(name=src.name))
    if suffix not in FORMATS:
        raise SceneError(f"unsupported format {src.suffix!r}: use {', '.join(FORMATS)}")
    if not src.is_file():
        raise SceneError(f"file not found: {src}")
    stat = src.stat()
    key = hashlib.sha1(
        f"{CACHE_VERSION}|{src.resolve()}|{stat.st_mtime_ns}|{max_faces}".encode()
    ).hexdigest()
    out = out_dir / f"{key[:16]}.glb"
    scene, building = _load(src)
    before = _faces(scene)
    if before == 0:
        raise SceneError(f"{src.name} has no mesh")
    # a building is not simplified: its flat walls are light, and their edges matter
    if before > max_faces and building is None:
        ratio = max_faces / before
        for name, g in list(scene.geometry.items()):
            if isinstance(g, trimesh.Trimesh) and len(g.faces) > 100:
                scene.geometry[name] = g.simplify_quadric_decimation(
                    face_count=max(4, int(len(g.faces) * ratio))
                )
    if not out.exists():
        out_dir.mkdir(parents=True, exist_ok=True)
        scene.export(out)
    return SceneInfo(
        source=str(src),
        path=str(out),
        meshes=len(scene.geometry),
        faces_before=before,
        faces=_faces(scene),
        building=building,
    )


def properties(src: Path, guid: str) -> list[PropertyGroup]:
    """Everything the file says about one of its elements."""
    reader = datasmith if src.suffix.lower() == ".udatasmith" else ifc_data
    return reader.properties(src, guid)
