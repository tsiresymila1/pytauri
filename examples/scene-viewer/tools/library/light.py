"""Heavy models made light enough to put a hundred of them in a garden."""

import io
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from trimesh.visual.material import PBRMaterial

PICTURE = 512  # pixels


def load(path: Path) -> list[trimesh.Trimesh]:
    """One mesh per material, in place."""
    scene = trimesh.load(path, process=False)
    by_material: dict[str, list[trimesh.Trimesh]] = {}
    for mesh in scene.dump():
        by_material.setdefault(mesh.visual.material.name, []).append(mesh)
    return [_joined(same) for same in by_material.values()]


def simplified(mesh: trimesh.Trimesh, faces: int) -> trimesh.Trimesh:
    """The simplifier only knows positions: each new corner takes the picture of the
    nearest old one."""
    if len(mesh.faces) <= faces:
        return mesh
    welded, inverse = np.unique(mesh.vertices.round(5), axis=0, return_inverse=True)
    corners = inverse.ravel()[mesh.faces]
    corners = corners[(np.diff(np.sort(corners, axis=1), axis=1) > 0).all(axis=1)]
    points, triangles = fast_simplification.simplify(
        welded.astype(np.float32), corners.astype(np.int32), 1 - faces / len(corners)
    )
    _, nearest = cKDTree(mesh.vertices).query(points)
    return _mesh(points, triangles, mesh.visual.uv[nearest], mesh.visual.material)


def thinned(mesh: trimesh.Trimesh, share: float, faces: int) -> trimesh.Trimesh:
    """Leaves: some of them, larger, so that the crown stays as full."""
    number, leaf_of_vertex, center = _leaves(mesh)
    kept = np.random.default_rng(1).random(number) < share
    middle = center[leaf_of_vertex]
    larger = min(3.4, share**-0.5)
    vertices = middle + (mesh.vertices - middle) * larger
    chosen = mesh.faces[kept[leaf_of_vertex[mesh.faces[:, 0]]]]
    used, triangles = np.unique(chosen, return_inverse=True)
    light = _mesh(
        vertices[used],
        triangles.reshape(-1, 3),
        mesh.visual.uv[used],
        mesh.visual.material,
    )
    return simplified(light, faces)


def around(leaves: trimesh.Trimesh, box: tuple[float, float, float]) -> trimesh.Trimesh:
    """The same leaves, scattered on the sides and the top of a box."""
    number, leaf_of_vertex, center = _leaves(leaves)
    random = np.random.default_rng(2)
    size = np.array(box)
    places = (random.random((number, 3)) - 0.5) * size
    areas = np.array([size[1] * size[2], size[0] * size[2], size[0] * size[1]])
    side = random.choice(3, number, p=areas / areas.sum())
    sign = np.where(side == 1, 1, random.choice([-1, 1], number))  # not under it
    places[np.arange(number), side] = sign * size[side] / 2
    places[:, 1] += size[1] / 2
    leaves.vertices += (places - center)[leaf_of_vertex]
    return leaves


def _leaves(mesh: trimesh.Trimesh) -> tuple[int, np.ndarray, np.ndarray]:
    """How many pieces hold together, the piece of each vertex, the middle of each piece."""
    welded, inverse = np.unique(mesh.vertices.round(5), axis=0, return_inverse=True)
    corners = inverse.ravel()[mesh.faces]
    links = coo_matrix(
        (
            np.ones(len(corners) * 2, bool),
            np.hstack([corners[:, :2].T, corners[:, 1:].T]),
        ),
        shape=(len(welded), len(welded)),
    )
    number, leaf = connected_components(links, directed=False)
    leaf_of_vertex = leaf[inverse.ravel()]
    size = np.maximum(np.bincount(leaf_of_vertex, minlength=number), 1)
    sums = [np.bincount(leaf_of_vertex, axis, number) for axis in mesh.vertices.T]
    return number, leaf_of_vertex, np.stack(sums, axis=1) / size[:, None]


def outwards(crown: trimesh.Trimesh) -> np.ndarray:
    """Leaves lit as one round crown, not as confetti."""
    away = crown.vertices - crown.vertices.mean(axis=0) + [0, crown.extents[1] * 0.2, 0]
    return away / np.linalg.norm(away, axis=1)[:, None]


def standing(parts: list[trimesh.Trimesh], scale: float = 1) -> list[trimesh.Trimesh]:
    """On the ground, its foot at the origin."""
    low = np.min([p.bounds[0] for p in parts], axis=0)
    high = np.max([p.bounds[1] for p in parts], axis=0)
    move = [-(low[0] + high[0]) / 2, -low[1], -(low[2] + high[2]) / 2]
    for part in parts:
        part.apply_translation(move)
        part.apply_scale(scale)
    return parts


def rooted(parts: list[trimesh.Trimesh], scale: float) -> list[trimesh.Trimesh]:
    """A tree turns around its trunk, not around the middle of its crown."""
    points = np.vstack([p.vertices for p in parts])
    foot = points[points[:, 1] < points[:, 1].min() + 0.15].mean(axis=0)
    for part in parts:
        part.apply_translation([-foot[0], -points[:, 1].min(), -foot[2]])
        part.apply_scale(scale)
    return parts


def _mesh(
    vertices: np.ndarray, faces: np.ndarray, uv: np.ndarray, old: PBRMaterial
) -> trimesh.Trimesh:
    visual = trimesh.visual.TextureVisuals(uv=uv, material=old)
    return trimesh.Trimesh(vertices, faces, visual=visual, process=False)


def _joined(meshes: list[trimesh.Trimesh]) -> trimesh.Trimesh:
    starts = np.cumsum([0, *(len(m.vertices) for m in meshes[:-1])])
    old = meshes[0].visual.material
    material = PBRMaterial(
        name=old.name,
        baseColorTexture=_small(old.baseColorTexture) if old.baseColorTexture else None,
        baseColorFactor=old.baseColorFactor,
        roughnessFactor=0.75,
        metallicFactor=0,
        doubleSided=True,
    )
    return _mesh(
        np.vstack([m.vertices for m in meshes]),
        np.vstack([m.faces + s for m, s in zip(meshes, starts, strict=True)]),
        np.vstack([m.visual.uv for m in meshes]),
        material,
    )


def _small(picture: Image.Image) -> Image.Image:
    """Kept as a JPEG in the .glb."""
    file = io.BytesIO()
    picture.convert("RGB").resize((PICTURE, PICTURE)).save(file, "JPEG", quality=82)
    return Image.open(file)
