"""Makes src/assets/library/*.glb: what can be put around a building.

    uv run --no-project --with trimesh,scipy,scikit-image,fast-simplification,pillow \
        python tools/library/build.py <folder of the Poly Haven models, as glTF 1K>

Then `thumbnails.py`, in Blender, draws their pictures.
"""

import sys
from pathlib import Path

import light
import trimesh
from people import people
from trimesh.visual.material import PBRMaterial

HERE = Path(__file__).parent
OUT = HERE.parents[1] / "src/assets/library"
TRAFFIC = HERE.parents[2] / "ridge-run/src/assets/traffic.glb"
FACES = 9_000  # for a piece of furniture

FURNITURE = {
    "sofa": "sofa_02",
    "armchair": "modern_arm_chair_01",
    "lounge-chair": "mid_century_lounge_chair",
    "coffee-table": "modern_coffee_table_01",
    "dining-table": "round_wooden_table_01",
    "dining-chair": "dining_chair_02",
    "cabinet": "modern_wooden_cabinet",
    "potted-plant": "potted_plant_01",
    "planter": "planter_box_01",
    "picnic-table": "wooden_picnic_table",
    "bench": "painted_wooden_bench",
    "garden-set": "outdoor_table_chair_set_01",
    "street-lamp": "street_lamp_01",
}
WHEELS = [(x, z) for x in (-0.79, 0.79) for z in (-1.32, 1.36)]
WHEEL_HEIGHT = 0.33


def tree(models: Path, name: str, scale: float, share: float) -> list[trimesh.Trimesh]:
    parts = []
    for mesh in light.load(models / name / f"{name}.gltf"):
        kind = mesh.visual.material.name
        if "leaves" in kind:
            parts.append(light.thinned(mesh, share, 34_000))
        else:
            parts.append(light.simplified(mesh, 3_000 if "trunk" in kind else 6_000))
    return light.rooted(parts, scale)


def hedge(models: Path) -> list[trimesh.Trimesh]:
    """A clipped box, 2 m long, made of the leaves of the tree."""
    heart = trimesh.creation.box((1.9, 0.98, 0.42))
    heart.apply_translation([0, 0.5, 0])
    heart.visual = trimesh.visual.TextureVisuals(
        material=PBRMaterial(name="heart", baseColorFactor=[22, 30, 14, 255])
    )
    crown = next(
        m
        for m in light.load(models / "tree_small_02/tree_small_02.gltf")
        if "leaves" in m.visual.material.name
    )
    return [heart, light.around(light.thinned(crown, 0.12, 22_000), (2, 1.1, 0.55))]


def car() -> list[trimesh.Trimesh]:
    scene = trimesh.load(TRAFFIC)
    parts = []
    for name in scene.graph.nodes_geometry:
        place, geometry = scene.graph[name]
        if name.startswith("van"):
            continue
        for x, z in WHEELS if name.startswith("wheel") else [(None, None)]:
            part = scene.geometry[geometry].copy()
            part.apply_transform(place)
            if x is not None:
                part.apply_translation([x, WHEEL_HEIGHT, z])
            if part.visual.material.name == "paint":
                part.visual.material = PBRMaterial(
                    name="paint",
                    baseColorFactor=[44, 72, 104, 255],
                    roughnessFactor=0.3,
                )
            parts.append(part)
    return light.standing(parts)


def write(name: str, parts: list[trimesh.Trimesh]) -> None:
    scene = trimesh.Scene()
    for i, part in enumerate(parts):
        if "leaves" in part.visual.material.name:
            part.vertex_normals = light.outwards(part)
        part.vertex_normals  # noqa: B018 - computed now, so that they are in the file
        scene.add_geometry(part, geom_name=f"{name}-{i}")
    file = OUT / f"{name}.glb"
    scene.export(file, include_normals=True)
    faces = sum(len(p.faces) for p in parts)
    print(
        f"{name:16}{faces:8} faces{file.stat().st_size // 1000:7} KB",
        scene.extents.round(2),
    )


def main(models: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    write("tree", tree(models, "tree_small_02", 1.6, 0.17))
    write("wide-tree", tree(models, "island_tree_02", 1.7, 0.2))
    write("hedge", hedge(models))
    for name, body in people().items():
        write(name, [body])
    write("car", car())
    for name, source in FURNITURE.items():
        parts = light.load(models / source / f"{source}.gltf")
        total = sum(len(p.faces) for p in parts)
        share = min(1, FACES / total)
        parts = [light.simplified(p, max(60, int(len(p.faces) * share))) for p in parts]
        write(name, light.standing(parts))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
