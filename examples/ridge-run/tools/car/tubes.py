"""A skin around a path: fingers, arms, seams, the rim of the steering wheel."""

from collections.abc import Sequence

import numpy as np
from mesh import Mesh
from primitives import Vector, finished


def tube(
    path: Sequence[Vector],
    radii: Sequence[float | tuple[float, float]],
    side: Vector,
    around: int = 12,
    closed: bool = False,
) -> Mesh:
    """A skin around a path, with round ends. A radius may be a pair: along `side`, then across.

    `closed`: the last point of the path is the first one again.
    """
    points = np.array(path, float)
    sizes = np.array([r if isinstance(r, tuple) else (r, r) for r in radii])
    if closed:
        points, sizes = points[:-1], sizes[:-1]
        along = np.roll(points, -1, 0) - np.roll(points, 1, 0)
    else:
        along = np.gradient(points, axis=0)
        # two smaller rings at each end make a cap
        for turn in (1, 0.45):
            tips = [(0, -1), (-1, 1)]
            grown = [
                points[e]
                + s * _unit(along[e]) * sizes[e].min() * (0.55 if turn == 1 else 0.38)
                for e, s in tips
            ]
            points = np.vstack([grown[0], points, grown[1]])
            share = 0.82 if turn == 1 else 0.35
            sizes = np.vstack([sizes[0] * share, sizes, sizes[-1] * share])
            along = np.vstack([along[0], along, along[-1]])
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    first = np.array(side, float) - along * (along @ np.array(side, float))[:, None]
    first /= np.linalg.norm(first, axis=1, keepdims=True)
    second = np.cross(along, first)
    angles = np.linspace(0, 2 * np.pi, around, endpoint=False)
    vertices = (
        points[:, None]
        + first[:, None] * (np.cos(angles)[None, :, None] * sizes[:, None, :1])
        + second[:, None] * (np.sin(angles)[None, :, None] * sizes[:, None, 1:])
    ).reshape(-1, 3)
    n, rings = len(points), len(points) if closed else len(points) - 1
    faces: list = [
        (
            r * around + k,
            r * around + (k + 1) % around,
            (r + 1) % n * around + (k + 1) % around,
            (r + 1) % n * around + k,
        )
        for r in range(rings)
        for k in range(around)
    ]
    if not closed:
        faces += [
            tuple(range(around))[::-1],
            tuple(range((n - 1) * around, n * around)),
        ]
    return finished(vertices, faces, 180)


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v)
