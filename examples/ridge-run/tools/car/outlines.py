"""Outlines drawn flat, seen from the side, the front or above, then pressed on the car.

Each one is a function of points (n, 3) to a distance: negative inside the outline.
"""

from collections.abc import Callable, Sequence

import numpy as np

Outline = Callable[[np.ndarray], np.ndarray]


def rounded(
    points: Sequence[tuple[float, float]],
    radius: float,
    view: str,
    where: Outline | None = None,
) -> Outline:
    """A polygon with round corners. `view`: "side" (z, y), "front" (|x|, y), "top" (|x|, z).

    `where` limits it to a part of the car: the same outline would also mark the other end.
    """
    polygon = np.array(points, float)
    axes = {"side": (2, 1), "front": (0, 1), "top": (0, 2)}[view]

    def distance(p: np.ndarray) -> np.ndarray:
        flat = np.stack([np.abs(p[:, a]) if a == 0 else p[:, a] for a in axes], 1)
        # shrink, then grow back by `radius`: this rounds the corners
        d = _polygon(flat, _inset(polygon, radius)) - radius
        return np.maximum(d, where(p)) if where else d

    return distance


def circle(z: float, y: float, radius: float, where: Outline) -> Outline:
    return lambda p: np.maximum(np.hypot(p[:, 2] - z, p[:, 1] - y) - radius, where(p))


def beyond(axis: int, limit: float) -> Outline:
    """Where |x| (axis 0), y or z is more than `limit`; the end of the car when negative."""
    if axis == 0:
        return lambda p: limit - np.abs(p[:, 0])
    return lambda p: np.sign(limit) * (limit - p[:, axis])


def _polygon(p: np.ndarray, polygon: np.ndarray) -> np.ndarray:
    """Signed distance to a closed polygon."""
    nearest = np.full(len(p), np.inf)
    inside = np.zeros(len(p), bool)
    for a, b in zip(polygon, np.roll(polygon, -1, 0), strict=True):
        edge, to = b - a, p - a
        t = np.clip(to @ edge / (edge @ edge), 0, 1)
        nearest = np.minimum(nearest, np.linalg.norm(to - t[:, None] * edge, axis=1))
        crosses = (a[1] > p[:, 1]) != (b[1] > p[:, 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            inside ^= crosses & (p[:, 0] < a[0] + edge[0] * to[:, 1] / edge[1])
    return np.where(inside, -nearest, nearest)


def _inset(polygon: np.ndarray, by: float) -> np.ndarray:
    """Every side moved inwards."""
    after, before = np.roll(polygon, -1, 0) - polygon, polygon - np.roll(polygon, 1, 0)
    area = np.cross(polygon, np.roll(polygon, -1, 0)).sum()
    turn = np.array([[0, -1], [1, 0]]) * np.sign(area)
    n1 = (before / np.linalg.norm(before, axis=1, keepdims=True)) @ turn.T
    n2 = (after / np.linalg.norm(after, axis=1, keepdims=True)) @ turn.T
    return polygon + by * (n1 + n2) / (1 + (n1 * n2).sum(1, keepdims=True))
