"""IFC (BIM) files to a trimesh scene, with ifcopenshell (optional: the `ifc` extra)."""

import math
import os
from pathlib import Path

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

from scene_viewer.errors import SceneError


def load(src: Path) -> trimesh.Scene:
    """One mesh per element and material, in world coordinates, Y up like glTF."""
    try:
        import ifcopenshell  # noqa: PLC0415
        import ifcopenshell.geom  # noqa: PLC0415
    except ImportError:
        raise SceneError("IFC files need ifcopenshell: uv sync --extra ifc") from None
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    model = ifcopenshell.open(str(src))
    shapes = ifcopenshell.geom.iterator(settings, model, os.cpu_count() or 1)
    scene = trimesh.Scene()
    more = shapes.initialize()
    while more:
        shape = shapes.get()
        geometry = shape.geometry
        vertices = np.array(geometry.verts).reshape(-1, 3)
        faces = np.array(geometry.faces).reshape(-1, 3)
        ids = np.array(geometry.material_ids)
        for i in np.unique(ids):
            mesh = trimesh.Trimesh(vertices, faces[ids == i], process=False)
            mesh.remove_unreferenced_vertices()
            mesh.unmerge_vertices()  # flat walls
            mesh.visual = trimesh.visual.TextureVisuals(
                material=_material(geometry.materials[i] if i >= 0 else None)
            )
            scene.add_geometry(mesh, geom_name=f"{shape.guid}-{i}")
        more = shapes.next()
    # IFC is Z up
    scene.apply_transform(
        trimesh.transformations.rotation_matrix(-math.pi / 2, (1, 0, 0))
    )
    return scene


def _material(style: object) -> PBRMaterial:
    rgb, alpha = (0.8, 0.8, 0.8), 1.0
    if style is not None:
        c = style.diffuse  # pyright: ignore[reportAttributeAccessIssue]
        rgb = (c.r(), c.g(), c.b())
        transparency = style.transparency  # pyright: ignore[reportAttributeAccessIssue]
        if not math.isnan(transparency):  # NaN: not set in the file
            alpha = 1.0 - transparency
    return PBRMaterial(
        baseColorFactor=[round(255 * v) for v in (*rgb, alpha)],
        alphaMode="BLEND" if alpha < 1 else "OPAQUE",
        roughnessFactor=0.8,
        metallicFactor=0.0,
    )
