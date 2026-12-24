"""A small town on the road: where it is, and its houses."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.floating]

LENGTH = 440.0
MARGIN = 160.0  # metres kept free on both sides of the start line
RAMP = 40.0  # metres to go from the mountain to the flat ground of the town
FRONT = 13.5  # from the centre line to the first row of houses
SECOND_ROW = 34.0
FLOOR = 3.1


@dataclass
class Town:
    start: int  # first point of the centre line
    points: int
    houses: NDArray[
        np.float32
    ]  # (m, 8): x, y, z, yaw, width, height, depth, tint 0 to 1


def build(
    rng: np.random.Generator, road: Array, curvature: Array, spacing: float
) -> Town:
    """`curvature` in 1 / m, positive when the road turns left."""
    points = round(LENGTH / spacing)
    start = _straightest(curvature, points, round(MARGIN / spacing))
    houses = [
        house
        for side in (1, -1)
        for front, chance in ((FRONT, 0.94), (SECOND_ROW, 0.7))
        for house in _row(
            rng, road, curvature, (start, points), side * front, chance, spacing
        )
    ]
    return Town(start, points, np.array(houses, np.float32).reshape(-1, 8))


def presence(town: Town, n: int, spacing: float) -> Array:
    """For each point of the road: 1 in the town, 0 in the mountain, in between around it."""
    after = (np.arange(n) - town.start) * spacing
    before = after - town.points * spacing
    return np.clip(1 - np.maximum(-after, before) / RAMP, 0, 1)


def _straightest(curvature: Array, points: int, margin: int) -> int:
    bend = np.convolve(
        np.abs(curvature), np.ones(points), "valid"
    )  # sum over each stretch
    return margin + int(bend[margin : len(curvature) - points - margin].argmin())


def _row(
    rng: np.random.Generator,
    road: Array,
    curvature: Array,
    stretch: tuple[int, int],
    front: float,
    chance: float,
    spacing: float,
) -> list[list[float]]:
    """Houses side by side, `front` metres left of the road (right when negative)."""
    start, points = stretch
    houses, along, side = [], 6.0, np.sign(front)
    while True:
        width, depth = rng.uniform(8, 13), rng.uniform(8, 11)
        height = FLOOR * rng.integers(2, 5) + 0.5
        gap = rng.uniform(4, 7) if rng.random() < 0.2 else rng.uniform(0.1, 0.8)
        offset = front + side * depth / 2
        here = min(start + round((along + width / 2) / spacing), len(road) - 1)
        # inside a bend, the same length of road leaves less room for the houses
        room = np.clip(1 - curvature[here] * offset, 0.4, 2)
        along += (width + gap) / room
        if along > (points - 2) * spacing:
            return houses
        if rng.random() > chance:
            continue
        x, y, z, to_road = _beside(road, here, offset)
        if np.hypot(road[:, 0] - x, road[:, 2] - z).min() > abs(offset) - 1.5:
            houses.append([x, y, z, to_road, width, height, depth, rng.random()])


def _beside(road: Array, i: int, offset: float) -> tuple[float, float, float, float]:
    """A place `offset` metres left of the road, and the yaw that looks at the road."""
    ahead = road[(i + 1) % len(road)] - road[i - 1]
    left = np.array([ahead[2], -ahead[0]]) / np.hypot(ahead[0], ahead[2])
    x, z = road[i, [0, 2]] + left * offset
    look = -left * np.sign(offset)
    return float(x), float(road[i, 1]), float(z), float(np.arctan2(look[0], look[1]))
