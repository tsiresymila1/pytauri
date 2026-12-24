"""Every seed must give a road that can be driven."""

import numpy as np
import pytest
from ridge_run.services import track


@pytest.mark.parametrize("seed", range(25))
def test_road_is_drivable(seed: int) -> None:
    t = track.generate(seed)
    step = np.roll(t.road, -1, 0) - t.road
    flat = np.hypot(step[:, 0], step[:, 2])
    assert flat.max() < track.SPACING * 1.05  # evenly spaced, and closed
    assert (np.abs(step[:, 1]) / flat).max() < track.MAX_GRADE * 1.1
    assert track.radius_of_curvature(t.road).min() >= track.MIN_RADIUS * 0.95
    assert 2_000 < flat.sum() < 8_000
    half = track.GRID * track.CELL / 2
    assert np.abs(t.road[:, [0, 2]]).max() < half - 20  # inside the terrain
    assert np.isfinite(t.heights).all()
    assert len(t.trees) > 1_000


@pytest.mark.parametrize("seed", range(25))
def test_houses_leave_the_road_free(seed: int) -> None:
    t = track.generate(seed)
    houses = t.town.houses
    assert len(houses) > 40
    x, z, depth = houses[:, 0], houses[:, 2], houses[:, 6]
    to_road = np.hypot(x[:, None] - t.road[:, 0], z[:, None] - t.road[:, 2]).min(1)
    assert (to_road - depth / 2).min() > 11  # the rails are at 8.4 m
    # and no house stands on the start line
    assert t.town.start * track.SPACING > 100


def test_same_seed_same_track() -> None:
    assert track.pack(track.generate(7)) == track.pack(track.generate(7))
    assert track.pack(track.generate(7)) != track.pack(track.generate(8))
