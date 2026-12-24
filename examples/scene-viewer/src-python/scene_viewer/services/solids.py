"""The volume of a shape, when it has one: only a closed shape has an inside."""

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.floating]
SAME = 1e-3  # metres: closer than this, two points are the same


def signed_volume(vertices: Array, faces: NDArray[np.integer]) -> float:
    """Negative when the faces look inside."""
    a, b, c = (vertices[faces[:, i]] - vertices.mean(0) for i in range(3))
    return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)


def volume(vertices: Array, faces: NDArray[np.integer]) -> float | None:
    """`None` when the shape is not closed: many ceilings and pieces of furniture are not,
    and a number would mean nothing."""
    if not _closed(vertices, faces):
        return None
    return abs(signed_volume(vertices, faces))


def _closed(vertices: Array, faces: NDArray[np.integer]) -> bool:
    points, corners = np.unique(vertices.round(5), axis=0, return_inverse=True)
    a, b, c = corners.ravel()[faces].T
    edges = np.vstack([np.stack(pair, axis=1) for pair in ((a, b), (b, c), (c, a))])
    edges = edges[edges[:, 0] != edges[:, 1]]
    forward = edges[:, 0] < edges[:, 1]
    unique, which, uses = np.unique(
        np.sort(edges, axis=1), axis=0, return_inverse=True, return_counts=True
    )
    ways = np.bincount(which.ravel(), np.where(forward, 1, -1), len(unique))
    alone = uses % 2 == 1  # an edge of a closed shape has a face on each side
    return _lines_match(points[unique[alone]], ways[alone])


def _lines_match(edges: Array, ways: Array) -> bool:
    """A long edge may face several short ones, where a wall was cut by another: along
    their line, everything that goes one way must come back."""
    while len(edges):
        start, end = edges[np.ptp(edges, axis=1).max(axis=1).argmax()]  # a long one
        along = (end - start) / np.linalg.norm(end - start)
        places = (edges - start) @ along
        away = edges - start - places[..., None] * along
        here = np.linalg.norm(away, axis=2).max(axis=1) < SAME
        stops = np.concatenate([places[here, 0], places[here, 1]])
        steps = np.concatenate([ways[here], -ways[here]])
        order = stops.argsort()
        stops, steps = stops[order], steps[order]
        apart = np.append(np.diff(stops) > SAME, True)
        if steps.cumsum()[apart].any():
            return False
        edges, ways = edges[~here], ways[~here]
    return True
