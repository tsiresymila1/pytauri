"""The driver. What moves in the game is on its own: steering wheel, head, arms.

Those parts are modelled around their own origin, then put in place by `JOINTS`; the game
reads the places from the file (src/scene/driver.ts).
"""

import math
from collections.abc import Iterator

import numpy as np
from mesh import Mesh, join, split
from outlines import rounded
from primitives import beam, box, cushion, ellipsoid, lathe

SEAT = 0.36  # x
WHEEL_AT = (SEAT, 0.80, 0.27)
WHEEL_TILT = 0.42
GRIP = 0.172  # from the middle of the steering wheel to a hand
UPPER_ARM, FOREARM = 0.29, 0.27

Part = tuple[str, Mesh]


def body() -> Iterator[Part]:
    """What stays in the seat."""
    yield (
        "suit",
        join(
            cushion((0.40, 0.46, 0.23), (SEAT, 0.73, -0.215), tilt=0.22),  # chest
            cushion((0.46, 0.15, 0.17), (SEAT, 0.885, -0.245), tilt=0.22),  # shoulders
            *(
                beam(
                    (SEAT + s * 0.09, 0.53, -0.12),
                    (SEAT + s * 0.12, 0.57, 0.36),
                    (0.15, 0.15),
                    (0.12, 0.12),
                    0.05,
                )
                for s in (1, -1)
            ),
            beam(
                (SEAT, 0.92, -0.25), (SEAT, 0.99, -0.24), (0.11, 0.11), soft=0.04
            ),  # neck
        ),
    )
    yield (
        "belt",
        join(
            *(
                beam(
                    (SEAT + s * 0.10, 0.93, -0.17),
                    (SEAT + s * 0.05, 0.56, -0.05),
                    (0.05, 0.012),
                    soft=0.003,
                )
                for s in (1, -1)
            )
        ),
    )
    yield (
        "plastic",
        beam((SEAT, 0.79, 0.29), (SEAT, 0.70, 0.52), (0.07, 0.07), soft=0.02),
    )  # column


def helmet() -> Iterator[Part]:
    shell = ellipsoid((0.255, 0.275, 0.305), (0, 0, 0))
    opening = rounded(
        [(0.02, -0.045), (0.02, 0.055), (0.3, 0.06), (0.3, -0.05)], 0.02, "side"
    )
    visor, shell = split(shell, opening)
    stripe, shell = split(shell, lambda p: np.abs(p[:, 0]) - 0.032)
    yield "helmet", shell
    yield "caliper", stripe  # same orange as the brakes
    yield "gloss", visor.moved(-0.003)


def steering() -> Iterator[Part]:
    """In the plane of x and y, facing the driver, with his hands on it."""
    ring = [
        (0.17 + 0.015 * math.cos(a), 0.015 * math.sin(a))
        for a in np.linspace(0, 2 * math.pi, 13)
    ]
    hub = [(0.0, 0.02), (0.045, 0.015), (0.05, -0.02), (0.0, -0.03)]
    turned = join(lathe(ring, 48, 180), lathe(hub, 24))
    facing = [2, 1, 0]  # the axis goes from x to z
    wheel = Mesh(
        turned.vertices[:, facing], turned.normals[:, facing], turned.faces[:, ::-1]
    )
    yield (
        "plastic",
        join(
            wheel,
            box((0.32, 0.03, 0.02), (0, 0, 0), 0.006),
            box((0.035, 0.16, 0.02), (0, -0.085, 0), 0.006),
        ),
    )
    yield "glove", join(*(_hand(s) for s in (1, -1)))


def _hand(side: int) -> Mesh:
    return join(
        cushion((0.062, 0.095, 0.060), (side * GRIP, 0.0, 0.008)),
        cushion((0.030, 0.045, 0.045), (side * (GRIP - 0.028), 0.045, 0.012)),  # thumb
    )


def arm(length: float, start: float, end: float) -> Iterator[Part]:
    """Along z, from a joint to the next."""
    yield (
        "suit",
        beam(
            (0, 0, -0.02),
            (0, 0, length + 0.015),
            (start, start),
            (end, end),
            min(start, end) * 0.42,
        ),
    )


def _wheel_turn() -> np.ndarray:
    """Its z axis comes back to the chest of the driver."""
    c, s = math.cos(WHEEL_TILT), math.sin(WHEEL_TILT)
    return np.array([[-1, 0, 0], [0, c, s], [0, s, -c]])


# name: position, rotation; the game finds them by name
JOINTS = {
    "steering": (WHEEL_AT, _wheel_turn()),
    "helmet": ((SEAT, 1.075, -0.235), np.eye(3)),
    "shoulder_left": ((SEAT + 0.195, 0.885, -0.235), np.eye(3)),
    "shoulder_right": ((SEAT - 0.195, 0.885, -0.235), np.eye(3)),
}
