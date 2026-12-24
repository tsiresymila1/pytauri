"""A mountain road from a seed: a closed centre line, the terrain around it, the trees."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.float32]

SPACING = 4.0
"""Metres between two points of the centre line."""
MIN_RADIUS = 24.0
MAX_GRADE = 0.10
CELL = 4.0
GRID = 384
"""The terrain is a GRID x GRID heightfield of CELL metre cells, centred on the origin."""
TREES = 6000


@dataclass
class Track:
    road: Floats  # (n, 3)
    heights: Floats  # (GRID, GRID), rows along z
    distance: Floats  # same grid: metres to the road
    trees: Floats  # (m, 4): x, y, z, scale


def generate(seed: int) -> Track:
    rng = np.random.default_rng(seed)
    road = _road(rng)
    heights, distance = _terrain(rng, road)
    return Track(road, heights, distance, _trees(rng, heights, distance))


def pack(track: Track) -> bytes:
    """Little endian: uint32 [road points, grid, trees], float32 cell, then the arrays."""
    head = np.array([len(track.road), GRID, len(track.trees)], "<u4").tobytes()
    cell = np.array([CELL], "<f4").tobytes()
    arrays = (track.road, track.heights, track.distance, track.trees)
    return head + cell + b"".join(a.astype("<f4").tobytes() for a in arrays)


def radius_of_curvature(road: NDArray[np.floating]) -> NDArray[np.floating]:
    p = road[:, [0, 2]].astype(float)
    a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    turn = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))
    step = (np.linalg.norm(a, axis=1) + np.linalg.norm(b, axis=1)) / 2
    return step / np.maximum(np.abs(turn), 1e-9)


def _road(rng: np.random.Generator) -> Floats:
    # a radius that is a function of the angle: the loop cannot cross itself
    t = np.linspace(0, 2 * np.pi, 8192, endpoint=False)
    k = np.arange(2, 12)
    amplitude = rng.uniform(0.35, 1.0, len(k)) / k**0.9
    phase = rng.uniform(0, 2 * np.pi, len(k))
    wave = (amplitude[:, None] * np.cos(k[:, None] * t + phase[:, None])).sum(0)
    wave /= np.abs(wave).max()
    strength = 0.5
    while True:  # soften the bends until every one can be driven
        r = 430 * (1 + strength * wave)
        flat = _resample(np.stack([r * np.cos(t), np.zeros_like(t), r * np.sin(t)], 1))
        if radius_of_curvature(flat).min() >= MIN_RADIUS:
            break
        strength *= 0.93
    s = np.linspace(0, 2 * np.pi, len(flat), endpoint=False)
    y = sum(
        rng.uniform(0.5, 1) / j * np.sin(j * s + rng.uniform(0, 6.28))
        for j in range(1, 7)
    )
    grade = np.abs(np.roll(y, -1) - y).max() / SPACING
    flat[:, 1] = 60 + y * min(45 / np.abs(y).max(), MAX_GRADE / grade)
    return flat.astype(np.float32)


def _resample(p: NDArray[np.floating]) -> NDArray[np.floating]:
    closed = np.vstack([p, p[:1]])
    along = np.concatenate(
        [[0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    )
    at = np.linspace(0, along[-1], round(along[-1] / SPACING), endpoint=False)
    return np.stack([np.interp(at, along, closed[:, i]) for i in range(3)], 1)


def _terrain(rng: np.random.Generator, road: Floats) -> tuple[Floats, Floats]:
    axis = (np.arange(GRID) - (GRID - 1) / 2) * CELL
    x, z = np.meshgrid(axis, axis)
    hills = np.zeros_like(x)
    for octave in range(8):
        for _ in range(4):
            angle, f = rng.uniform(0, 2 * np.pi), 0.0035 * 1.9**octave
            wave = x * np.cos(angle) + z * np.sin(angle)
            hills += 26 / 2.1**octave * np.sin(wave * f + rng.uniform(0, 6.28))
    hills += 60 + 0.00022 * (x**2 + z**2)  # a ring of summits closes the horizon
    distance = np.empty_like(x)
    level = np.empty_like(x)
    for row in range(GRID):  # row by row: keeps the memory small
        d2 = (x[row][:, None] - road[:, 0]) ** 2 + (z[row][:, None] - road[:, 2]) ** 2
        nearest = d2.argmin(1)
        distance[row] = np.sqrt(d2[np.arange(GRID), nearest])
        level[row] = road[nearest, 1]
    blend = np.clip((distance - 14) / 90, 0, 1)
    blend = blend * blend * (3 - 2 * blend)
    heights = (level - 0.8) * (1 - blend) + hills * blend
    return heights.astype(np.float32), distance.astype(np.float32)


def _trees(rng: np.random.Generator, heights: Floats, distance: Floats) -> Floats:
    cell = rng.uniform(1, GRID - 2, (TREES * 3, 2))
    i, j = cell.astype(int).T
    u, v = (cell - np.floor(cell)).T
    near = distance[i, j]
    # dense by the road, sparse far away: that is where the player looks
    keep = (near > 17) & (rng.uniform(0, 1, len(cell)) < np.exp(-near / 160))
    i, j, u, v, cell = i[keep], j[keep], u[keep], v[keep], cell[keep]
    y = (
        heights[i, j] * (1 - u) * (1 - v)
        + heights[i + 1, j] * u * (1 - v)
        + heights[i, j + 1] * (1 - u) * v
        + heights[i + 1, j + 1] * u * v
    )
    pos = (cell - (GRID - 1) / 2) * CELL
    trees = np.stack([pos[:, 1], y - 0.4, pos[:, 0], rng.uniform(0.7, 1.7, len(y))], 1)
    return trees[:TREES].astype(np.float32)
