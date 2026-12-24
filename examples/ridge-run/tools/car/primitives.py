"""Simple solids with softened edges, for everything that is not the skin."""

import math
from collections.abc import Sequence

import bpy
import numpy as np
from mesh import Mesh, from_blender, to_blender

Vector = tuple[float, float, float]


def beam(
    start: Vector,
    end: Vector,
    size: tuple[float, float],
    end_size: tuple[float, float] | None = None,
    soft: float = 0.004,
) -> Mesh:
    """A bar between two points. `size`: its thickness across, then along its own "up"."""
    a, b = np.array(start, float), np.array(end, float)
    along = (b - a) / np.linalg.norm(b - a)
    reference = np.array([1.0, 0, 0]) if abs(along[0]) < 0.9 else np.array([0, 1.0, 0])
    across = np.cross(along, reference)
    across /= np.linalg.norm(across)
    up = np.cross(across, along)
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    vertices = [
        point + across * s * width / 2 + up * t * height / 2
        for point, (width, height) in ((a, size), (b, end_size or size))
        for s, t in corners
    ]
    faces = [
        (3, 2, 1, 0),
        (4, 5, 6, 7),
        *((i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)),
    ]
    return _softened(np.array(vertices), faces, soft)


def blade(
    path: Sequence[Vector], depth: float, thickness: float, soft: float = 0.003
) -> Mesh:
    """A flat strip along a path that goes across the car; `depth` goes backwards."""
    corners = np.array(
        [(0, 0, 0), (0, 0, -depth), (0, -thickness, -depth), (0, -thickness, 0)]
    )
    vertices = (np.array(path)[:, None] + corners).reshape(-1, 3)
    last = len(vertices) - 4
    faces: list = [(0, 1, 2, 3), (last + 3, last + 2, last + 1, last)]
    for i in range(0, last, 4):
        faces += [
            (i + a, i + a + 4, i + b + 4, i + b)
            for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))
        ]
    return _finished(vertices, faces, 40, soft)


def box(size: Vector, at: Vector, soft: float = 0.01, tilt: float = 0.0) -> Mesh:
    """`tilt`: radians around x, the top going backwards."""
    corners = (
        np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
        * np.array(size)
        / 2
    )
    faces = [
        (0, 1, 3, 2),
        (4, 6, 7, 5),
        (0, 4, 5, 1),
        (2, 3, 7, 6),
        (0, 2, 6, 4),
        (1, 5, 7, 3),
    ]
    c, s = math.cos(tilt), math.sin(tilt)
    turn = np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
    return _softened(corners @ turn.T + np.array(at), faces, soft)


def lathe(
    outline: Sequence[tuple[float, float]], segments: int = 48, sharp: float = 30
) -> Mesh:
    """A [radius, x] outline turned around the x axis."""
    rows = np.array(outline)
    angles = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    vertices = np.array(
        [(x, r * math.cos(a), r * math.sin(a)) for r, x in rows for a in angles]
    )
    faces = [
        (
            i * segments + j,
            i * segments + (j + 1) % segments,
            (i + 1) * segments + (j + 1) % segments,
            (i + 1) * segments + j,
        )
        for i in range(len(rows) - 1)
        for j in range(segments)
    ]
    return _finished(vertices, faces, sharp)


def ellipsoid(size: Vector, at: Vector) -> Mesh:
    fine = max(size) > 0.12
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=28 if fine else 12, ring_count=14 if fine else 7
    )
    obj = bpy.context.object
    mesh = from_blender(obj)
    bpy.data.objects.remove(obj)
    normals = mesh.normals / np.array(size)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    return Mesh(mesh.vertices * np.array(size) / 2 + np.array(at), normals, mesh.faces)


def cushion(size: Vector, at: Vector, tilt: float = 0.0) -> Mesh:
    """A box swollen like upholstery."""
    return box(size, at, soft=min(size) * 0.42, tilt=tilt)


def turned(mesh: Mesh, angle: float) -> Mesh:
    """Around the x axis."""
    c, s = math.cos(angle), math.sin(angle)
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return Mesh(mesh.vertices @ turn.T, mesh.normals @ turn.T, mesh.faces)


def placed(mesh: Mesh, at: Vector) -> Mesh:
    return Mesh(mesh.vertices + np.array(at), mesh.normals, mesh.faces)


def mirrored(mesh: Mesh) -> Mesh:
    """The same on the other side of the car."""
    flip = np.array([-1, 1, 1])
    return Mesh(
        mesh.vertices * flip, mesh.normals * flip, np.asarray(mesh.faces)[:, ::-1]
    )


def _softened(vertices: np.ndarray, faces: list, soft: float) -> Mesh:
    return _finished(vertices, faces, 180, soft)


def _finished(
    vertices: np.ndarray, faces: list, sharp: float, soft: float = 0.0
) -> Mesh:
    obj = to_blender("solid", Mesh(vertices, np.zeros_like(vertices), faces))
    if soft:
        bevel = obj.modifiers.new("soft", "BEVEL")
        bevel.width, bevel.segments = soft, 2 if soft > 0.012 else 1
        bevel.harden_normals = True
    if sharp < 180:
        split = obj.modifiers.new("sharp", "EDGE_SPLIT")
        split.split_angle = math.radians(sharp)
    mesh = from_blender(obj)
    bpy.data.objects.remove(obj)
    return mesh
