"""A triangle mesh as arrays, and the few operations the car is made with."""

from collections.abc import Callable
from dataclasses import dataclass

import bpy
import numpy as np
from mathutils import Matrix

TO_BLENDER = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])  # game axes to Z up


@dataclass
class Mesh:
    vertices: np.ndarray  # (n, 3)
    normals: np.ndarray  # (n, 3)
    faces: np.ndarray | list  # (m, 3), or polygons before triangulation

    def moved(self, distance: float) -> "Mesh":
        """Pushed along its normals; negative goes inside the car."""
        return Mesh(self.vertices + self.normals * distance, self.normals, self.faces)


def to_blender(
    name: str, mesh: Mesh, material: bpy.types.Material | None = None
) -> bpy.types.Object:
    data = bpy.data.meshes.new(name)
    data.from_pydata(
        (mesh.vertices @ TO_BLENDER.T).tolist(), [], [tuple(f) for f in mesh.faces]
    )
    data.shade_smooth()
    if np.abs(mesh.normals).max() > 0:
        data.normals_split_custom_set_from_vertices(
            (mesh.normals @ TO_BLENDER.T).tolist()
        )
    if material:
        data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def place(
    obj: bpy.types.Object, position: tuple[float, float, float], rotation: np.ndarray
) -> None:
    """Move an object, in the axes of the game."""
    matrix = np.eye(4)
    matrix[:3, :3] = TO_BLENDER @ rotation @ TO_BLENDER.T
    matrix[:3, 3] = TO_BLENDER @ np.array(position)
    obj.matrix_basis = Matrix(matrix.tolist())


def from_blender(obj: bpy.types.Object) -> Mesh:
    """The object with its modifiers applied, as triangles facing outwards."""
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = evaluated.to_mesh()
    data.calc_loop_triangles()
    vertices = np.array([v.co for v in data.vertices]) @ TO_BLENDER
    faces = np.array([t.vertices for t in data.loop_triangles])
    evaluated.to_mesh_clear()
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    if (
        np.einsum("ij,ij->", a, np.cross(b, c)) < 0
    ):  # the volume is negative: inside out
        faces = faces[:, ::-1]
    return Mesh(vertices, smooth_normals(vertices, faces), faces)


def smooth_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """At each vertex, the mean of its faces, the large ones counting more."""
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    face_normals = np.cross(b - a, c - a)
    normals = np.zeros_like(vertices)
    for i in range(3):
        np.add.at(normals, faces[:, i], face_normals)
    return normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)


def keep(mesh: Mesh, value: np.ndarray) -> Mesh:
    """The part of the mesh where `value`, given at each vertex, is positive.

    The triangles on the limit are cut, so the edge follows `value == 0` exactly.
    """
    inside = value > 0
    count = inside[mesh.faces].sum(1)
    faces = [mesh.faces[count == 3]]
    vertices, normals, cuts = list(mesh.vertices), list(mesh.normals), {}

    def cut(a: int, b: int) -> int:
        edge = (min(a, b), max(a, b))
        if edge not in cuts:
            a, b = edge
            t = value[a] / (value[a] - value[b])
            normal = mesh.normals[a] * (1 - t) + mesh.normals[b] * t
            vertices.append(mesh.vertices[a] * (1 - t) + mesh.vertices[b] * t)
            normals.append(normal / np.linalg.norm(normal))
            cuts[edge] = len(vertices) - 1
        return cuts[edge]

    new = []
    for face in mesh.faces[(count == 1) | (count == 2)]:
        alone = 1 if inside[face].sum() == 1 else 0
        turn = int(np.flatnonzero(inside[face] == alone)[0])
        a, b, c = np.roll(face, -turn)  # `a` is on its own side of the limit
        ab, ac = cut(a, b), cut(a, c)
        new += [(a, ab, ac)] if alone else [(ab, b, c), (ab, c, ac)]
    if new:
        faces.append(np.array(new))
    return _compact(np.array(vertices), np.array(normals), np.vstack(faces))


def refined(mesh: Mesh) -> Mesh:
    """Each triangle cut in four, for outlines thinner than the triangles.

    Only for a piece already cut out: its neighbours would not match any more.
    """
    f, n = mesh.faces, len(mesh.vertices)
    edges = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    unique, index = np.unique(edges, axis=0, return_inverse=True)
    ab, bc, ca = index.reshape(3, -1) + n
    a, b, c = f.T
    faces = np.vstack(
        [np.stack(t, 1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
    )
    normals = mesh.normals[unique].sum(1)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    return Mesh(
        np.vstack([mesh.vertices, mesh.vertices[unique].mean(1)]),
        np.vstack([mesh.normals, normals]),
        faces,
    )


def split(
    mesh: Mesh, distance: Callable[[np.ndarray], np.ndarray], gap: float = 0.0
) -> tuple[Mesh, Mesh]:
    """Inside and outside of a shape (`distance` < 0 inside), `gap` metres apart."""
    d = distance(mesh.vertices)
    return keep(mesh, -d - gap / 2), keep(mesh, d - gap / 2)


def rim(mesh: Mesh, depth: float) -> Mesh:
    """The folded edge of a panel: a strip that goes inside the car from its outline."""
    f = mesh.faces
    edges = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    _, first, uses = np.unique(
        np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True
    )
    a, b = edges[first[uses == 1]].T
    v, n = mesh.vertices, mesh.normals
    quads = np.stack([v[a], v[b], v[b] - n[b] * depth, v[a] - n[a] * depth], 1)
    facing = np.cross(quads[:, 3] - quads[:, 0], quads[:, 1] - quads[:, 0])
    facing /= np.maximum(np.linalg.norm(facing, axis=1, keepdims=True), 1e-12)
    corners = np.arange(len(a) * 4).reshape(-1, 4)
    faces = np.vstack([corners[:, [0, 3, 1]], corners[:, [1, 3, 2]]])
    return Mesh(quads.reshape(-1, 3), np.repeat(facing, 4, 0), faces)


def join(*meshes: Mesh) -> Mesh:
    offsets = np.cumsum([0] + [len(m.vertices) for m in meshes])
    return Mesh(
        np.vstack([m.vertices for m in meshes]),
        np.vstack([m.normals for m in meshes]),
        np.vstack(
            [np.asarray(m.faces) + o for m, o in zip(meshes, offsets, strict=False)]
        ),
    )


def mirrored(mesh: Mesh) -> Mesh:
    """The same on the other side of the car."""
    flip = np.array([-1, 1, 1])
    return Mesh(
        mesh.vertices * flip, mesh.normals * flip, np.asarray(mesh.faces)[:, ::-1]
    )


def _compact(vertices: np.ndarray, normals: np.ndarray, faces: np.ndarray) -> Mesh:
    used, index = np.unique(faces, return_inverse=True)
    return Mesh(vertices[used], normals[used], index.reshape(faces.shape))
