"""A procedural city block, so the app shows something without a file."""

import random
from pathlib import Path

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

from scene_viewer.services.convert import SceneInfo, _faces

PALETTE = [
    (232, 225, 214),
    (196, 204, 212),
    (160, 172, 186),
    (215, 190, 160),
    (120, 132, 150),
]


def _paint(
    mesh: trimesh.Trimesh,
    rgb: tuple[int, int, int],
    rough: float = 0.8,
    *,
    flat: bool = True,
) -> trimesh.Trimesh:
    if flat:
        mesh.unmerge_vertices()  # one normal per face: flat walls, sharp edges
    mesh.visual = trimesh.visual.TextureVisuals(
        material=PBRMaterial(
            baseColorFactor=[*rgb, 255], roughnessFactor=rough, metallicFactor=0.0
        )
    )
    return mesh


def build(out_dir: Path, seed: int = 7) -> SceneInfo:
    rng = random.Random(seed)
    scene = trimesh.Scene()
    ground = trimesh.creation.box(extents=(80, 0.2, 80))
    ground.apply_translation((0, -0.1, 0))
    scene.add_geometry(_paint(ground, (70, 76, 84), 0.95), geom_name="ground")
    for i in range(-3, 4):
        for j in range(-3, 4):
            if i == 0 or j == 0:
                continue  # streets
            h = rng.uniform(3, 18) if abs(i) + abs(j) > 2 else rng.uniform(14, 30)
            w, d = rng.uniform(5, 8), rng.uniform(5, 8)
            box = trimesh.creation.box(extents=(w, h, d))
            box.apply_translation((i * 10, h / 2, j * 10))
            scene.add_geometry(_paint(box, rng.choice(PALETTE)), geom_name=f"b{i}_{j}")
    sphere = trimesh.creation.icosphere(subdivisions=4, radius=2.5)
    sphere.apply_translation((0, 2.5, 0))
    scene.add_geometry(
        _paint(sphere, (230, 160, 60), 0.3, flat=False), geom_name="sphere"
    )
    out = out_dir / f"demo-{seed}.glb"
    out_dir.mkdir(parents=True, exist_ok=True)
    scene.export(out)
    faces = _faces(scene)
    assert np.isfinite(scene.bounds).all()
    return SceneInfo(
        source="",
        path=str(out),
        meshes=len(scene.geometry),
        faces_before=faces,
        faces=faces,
    )
