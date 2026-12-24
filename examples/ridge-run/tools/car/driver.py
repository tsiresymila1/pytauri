"""The driver. What moves in the game is on its own: steering wheel, head, arms.

Those parts are modelled around their own origin, then put in place by `JOINTS`; the game
reads the places from the file (src/scene/driver.ts).
"""

import math
from collections.abc import Iterator

import numpy as np
from hands import WRIST
from mesh import Mesh, join, split
from outlines import rounded
from primitives import beam, cushion, ellipsoid
from steering import RADIUS
from tubes import tube

SEAT = 0.36  # x
WHEEL_AT = (SEAT, 0.775, 0.315)
WHEEL_TILT = 0.40
UPPER_ARM, FOREARM = 0.29, 0.25  # to the elbow, to the wrist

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


def arm(length: float, start: float, end: float) -> Iterator[Part]:
    """Along z, from a joint to the next."""
    steps = np.linspace(0, 1, 15)
    # the cloth wrinkles near the joints
    wide = [
        (start + (end - start) * t) * (1 + 0.035 * math.sin(t * 34) * (2 * t - 1) ** 2)
        for t in steps
    ]
    path = [(0, 0, -0.01 + (length - 0.022) * t) for t in steps]
    yield "suit", tube(path, wide, (1, 0, 0), 16)


def _wheel_turn() -> np.ndarray:
    """Its z axis comes back to the chest of the driver."""
    c, s = math.cos(WHEEL_TILT), math.sin(WHEEL_TILT)
    return np.array([[-1, 0, 0], [0, c, s], [0, s, -c]])


# name: position, rotation; the game finds them by name
JOINTS = {
    "steering": (WHEEL_AT, _wheel_turn()),
    "helmet": ((SEAT, 1.075, -0.235), np.eye(3)),
    # on the steering wheel, whose x goes to the right of the driver
    "wrist_left": ((-RADIUS - WRIST[0], *WRIST[1:]), np.eye(3)),
    "wrist_right": ((RADIUS + WRIST[0], *WRIST[1:]), np.eye(3)),
    "shoulder_left": ((SEAT + 0.195, 0.885, -0.235), np.eye(3)),
    "shoulder_right": ((SEAT - 0.195, 0.885, -0.235), np.eye(3)),
}
