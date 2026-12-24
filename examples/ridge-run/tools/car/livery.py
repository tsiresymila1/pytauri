"""The colours of PyTauri: its logo in a white disc on the bonnet, the doors and the boot."""

import math
from collections.abc import Callable

import numpy as np
from mesh import Mesh, refined, split

Part = tuple[str, Mesh]
Flat = Callable[[np.ndarray], np.ndarray]  # points (n, 3) to right and down, metres

DISC = 0.155  # radius, metres
SMALL_DISC = 0.105
# the logo, in the units of website/public/assets/logo.svg (500 wide)
SIZE = 500
BLUE_CENTER = 175  # x and y; the yellow half is the same, turned by 180 degrees
RING, HALF_WIDTH, DOT = 137.5, 33.5, 62.5
OPENING = math.radians(65)  # on each side of the diagonal


def bonnet(p: np.ndarray) -> np.ndarray:
    return np.stack([-p[:, 0], 1.43 - p[:, 2]], 1)


def boot(p: np.ndarray) -> np.ndarray:
    return np.stack([-p[:, 0], -1.845 - p[:, 2]], 1)


def left_door(p: np.ndarray) -> np.ndarray:
    return np.stack([0.10 - p[:, 2], 0.60 - p[:, 1]], 1)


def right_door(p: np.ndarray) -> np.ndarray:
    return np.stack([p[:, 2] - 0.10, 0.60 - p[:, 1]], 1)


def badge(
    panel: Mesh,
    flat: Flat,
    where: Callable[[np.ndarray], np.ndarray] | None = None,
    radius: float = DISC,
) -> tuple[Mesh, list[Part]]:
    """Paint the logo on a panel. Returns what is left of the panel, and the parts."""

    def disc(p: np.ndarray) -> np.ndarray:
        d = np.linalg.norm(flat(p), axis=1) - radius
        return np.maximum(d, where(p)) if where else d

    white, panel = split(panel, disc)
    white = refined(refined(white))
    scale = SIZE / (radius * 1.52)
    blue, white = split(white, lambda p: _half(flat(p) * scale) / scale)
    yellow, white = split(white, lambda p: _half(-flat(p) * scale) / scale)
    return panel, [("white", white), ("logo_blue", blue), ("yellow", yellow)]


def _half(p: np.ndarray) -> np.ndarray:
    """Distance to the blue half: a dot in an open ring. `p` from the middle of the logo."""
    p = p - (BLUE_CENTER - SIZE / 2)
    radius = np.linalg.norm(p, axis=1)
    # the ring is open along the diagonal: fold it on one side of this line
    along, across = (
        (p[:, 0] + p[:, 1]) / math.sqrt(2),
        np.abs(p[:, 0] - p[:, 1]) / math.sqrt(2),
    )
    end = np.hypot(along - RING * math.cos(OPENING), across - RING * math.sin(OPENING))
    in_ring = np.arctan2(across, along) > OPENING
    ring = np.where(in_ring, np.abs(radius - RING), end) - HALF_WIDTH
    return np.minimum(ring, radius - DOT)
