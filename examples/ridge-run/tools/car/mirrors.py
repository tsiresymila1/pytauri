"""The three mirrors. Their glass is flat: the game shows what is behind the car in it."""

from collections.abc import Iterator

import numpy as np
from mesh import Mesh, join, keep, mirrored
from primitives import beam, box, ellipsoid
from tubes import tube

Part = tuple[str, Mesh]

SIDE = (0.905, 0.968, 0.505)
SIDE_SIZE = (0.215, 0.135, 0.17)
CUT = 0.468  # z where the shell stops and the glass is
CENTRE = (0.0, 1.128, 0.235)


def outside() -> Iterator[Part]:
    shell = ellipsoid(SIDE_SIZE, SIDE)
    shell = keep(shell, shell.vertices[:, 2] - CUT)
    yield "yellow", join(shell, mirrored(shell))
    border = [_edge(a, 0.99, CUT) for a in np.linspace(0, 2 * np.pi, 33)]
    border_mesh = tube(border, [0.0045] * len(border), (0, 0, 1), 8, closed=True)
    foot = beam(
        (0.795, 0.905, 0.52),
        (0.865, 0.935, 0.515),
        (0.060, 0.022),
        (0.045, 0.018),
        0.007,
    )
    yield "gloss", join(border_mesh, mirrored(border_mesh), foot, mirrored(foot))
    left = _glass(CUT + 0.006)
    yield "mirror_left", left
    yield "mirror_right", mirrored(left)


def inside() -> Iterator[Part]:
    x, y, z = CENTRE
    tilt = -0.10
    yield "gloss", box((0.232, 0.064, 0.024), (x, y, z + 0.014), 0.011, tilt=tilt)
    yield (
        "gloss",
        beam(
            (x, y + 0.01, z + 0.02),
            (x, y + 0.055, z + 0.085),
            (0.02, 0.02),
            (0.035, 0.012),
            0.005,
        ),
    )
    w, h = 0.108, 0.026
    corners = np.array([(w, -h, 0.0), (-w, -h, 0), (-w, h, 0), (w, h, 0)])
    corners += np.array([x, y, z + 0.0005])
    corners[:, 2] += (corners[:, 1] - y) * np.tan(tilt)
    yield (
        "mirror_center",
        Mesh(
            corners, np.tile([0.0, 0.0, -1.0], (4, 1)), np.array([(0, 1, 2), (0, 2, 3)])
        ),
    )


def _edge(angle: float, share: float, z: float) -> tuple[float, float, float]:
    """On the section of the shell."""
    size = share * np.sqrt(1 - ((CUT - SIDE[2]) / (SIDE_SIZE[2] / 2)) ** 2) / 2
    return (
        SIDE[0] + SIDE_SIZE[0] * size * np.cos(angle),
        SIDE[1] + SIDE_SIZE[1] * size * np.sin(angle),
        z,
    )


def _glass(z: float) -> Mesh:
    ring = [_edge(a, 0.985, z) for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
    vertices = np.array([(SIDE[0], SIDE[1], z), *ring])
    faces = np.array([(0, 1 + (i + 1) % 40, 1 + i) for i in range(40)])
    return Mesh(vertices, np.tile([0.0, 0.0, -1.0], (41, 1)), faces)
