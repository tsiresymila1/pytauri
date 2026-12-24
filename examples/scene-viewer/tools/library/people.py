"""Scale figures, as architects put in their models: smooth bodies without a face.

A body is a set of round cones (a bone, a radius at each end) melted together, then turned
into a mesh. Metres, y up, looking towards +z.
"""

import fast_simplification
import numpy as np
import trimesh
from skimage.measure import marching_cubes
from trimesh.visual.material import PBRMaterial

Bone = tuple[tuple[float, float, float], tuple[float, float, float], float, float]
MELT = 0.012  # metres: how softly two bones join
GRID = 0.011
FACES = 2600


def _both(bones: list[Bone]) -> list[Bone]:
    mirror = [((-a[0], *a[1:]), (-b[0], *b[1:]), r, s) for a, b, r, s in bones]
    return bones + mirror


TRUNK: list[Bone] = [
    ((0, 1.60, 0.01), (0, 1.67, 0.0), 0.078, 0.092),  # head
    ((0, 1.42, -0.01), (0, 1.56, 0.0), 0.052, 0.050),  # neck
    ((0, 1.16, 0.0), (0, 1.32, -0.01), 0.112, 0.120),  # chest
    ((0, 1.00, 0.0), (0, 1.14, 0.0), 0.106, 0.102),  # hips
    *_both(
        [
            ((0.06, 1.38, -0.01), (0.165, 1.375, -0.01), 0.062, 0.052),
            ((0.04, 1.02, 0.0), (0.078, 0.94, 0.0), 0.092, 0.086),
        ]
    ),
]


def _leg(side: float, knee: float, foot: float, lift: float = 0) -> list[Bone]:
    """`knee`, `foot`: how far forward; `lift`: the height of the heel."""
    x = 0.095 * side
    ankle = (x, 0.09 + lift, foot)
    toe = (x * 1.25, 0.045 + lift * 0.2, foot + 0.15)
    return [
        ((x * 0.9, 0.92, 0), (x, 0.50, knee), 0.088, 0.058),
        ((x, 0.50, knee), ankle, 0.057, 0.040),
        ((x, 0.045 + lift, foot - 0.02), toe, 0.044, 0.034),
    ]


def _arm(side: float, elbow: tuple, hand: tuple) -> list[Bone]:
    shoulder = (0.175 * side, 1.37, -0.01)
    elbow, hand = ((p[0] * side, *p[1:]) for p in (elbow, hand))
    palm = tuple(h + (h - e) * 0.28 for h, e in zip(hand, elbow, strict=True))
    return [
        (shoulder, elbow, 0.050, 0.038),
        (elbow, hand, 0.038, 0.027),
        (hand, palm, 0.030, 0.026),
    ]


STANDING = [
    *TRUNK,
    *_leg(1, 0.01, 0.0),
    *_leg(-1, 0.03, 0.05),
    *_arm(1, (0.235, 1.10, -0.03), (0.225, 0.87, 0.04)),
    *_arm(-1, (0.24, 1.10, -0.02), (0.13, 1.06, 0.17)),
]
# standing straight: the page bends the legs and the arms, see `scene/life.ts`
WALKING = [
    *TRUNK,
    *_leg(1, 0.01, 0.0),
    *_leg(-1, 0.01, 0.0),
    *_arm(1, (0.235, 1.10, -0.03), (0.225, 0.87, 0.04)),
    *_arm(-1, (0.235, 1.10, -0.03), (0.225, 0.87, 0.04)),
]
DRESSED = [
    *TRUNK,
    ((0, 0.98, 0), (0, 0.66, 0.0), 0.115, 0.150),  # a skirt
    ((0, 1.58, -0.05), (0, 1.45, -0.08), 0.085, 0.055),  # long hair
    *_leg(1, 0.0, 0.02),
    *_leg(-1, 0.02, -0.02),
    *_arm(1, (0.22, 1.11, -0.03), (0.215, 0.88, 0.03)),
    *_arm(-1, (0.22, 1.11, -0.02), (0.205, 0.89, 0.06)),
]


def figure(bones: list[Bone], height: float) -> trimesh.Trimesh:
    low, high = np.array([-0.45, -0.05, -0.55]), np.array([0.45, 1.85, 0.6])
    axes = [np.arange(a, b, GRID, np.float32) for a, b in zip(low, high, strict=True)]
    points = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1)
    melted = sum(np.exp(-_distance(points, *bone) / MELT) for bone in bones)
    field = -MELT * np.log(np.maximum(melted, 1e-30))
    vertices, faces, _, _ = marching_cubes(field, 0, spacing=(GRID,) * 3)
    ratio = 1 - FACES / len(faces)
    vertices, faces = fast_simplification.simplify(
        (vertices + low).astype(np.float32), faces.astype(np.int32), ratio
    )
    mesh = trimesh.Trimesh(vertices, faces)
    if mesh.volume < 0:
        mesh.invert()
    mesh.apply_translation([0, -mesh.bounds[0][1], 0])
    mesh.apply_scale(height / mesh.extents[1])
    material = PBRMaterial(
        name="person", baseColorFactor=[186, 180, 170, 255], roughnessFactor=0.8
    )
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    mesh.vertex_normals  # noqa: B018 - computed now, so that the .glb is smooth
    return mesh


def _distance(
    points: np.ndarray, a: tuple, b: tuple, ra: float, rb: float
) -> np.ndarray:
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    along = np.clip((points - a) @ (b - a) / np.dot(b - a, b - a), 0, 1)
    nearest = a + along[..., None] * (b - a)
    return np.linalg.norm(points - nearest, axis=-1) - (ra + (rb - ra) * along)


def people() -> dict[str, trimesh.Trimesh]:
    return {
        "person-standing": figure(STANDING, 1.78),
        "person-walking": figure(WALKING, 1.76),
        "woman": figure(DRESSED, 1.68),
        "child": figure(WALKING, 1.20),
    }
