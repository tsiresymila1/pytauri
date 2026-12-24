"""The cabin, seen through the glass: lining, dashboard, seats, steering wheel."""

import math
from collections.abc import Iterator

import numpy as np
from mesh import Mesh, join, keep
from primitives import box, cushion, lathe

DRIVER, PASSENGER = 0.36, -0.36  # x of the seats
FLOOR = 0.27

Part = tuple[str, Mesh]


def parts(skin: Mesh, windows: np.ndarray) -> Iterator[Part]:
    """`windows`: for each point of the skin, how far it is outside the glass."""
    yield "fabric", _lining(skin, windows)
    yield (
        "plastic",
        join(
            box((1.52, 0.05, 2.5), (0, FLOOR, -0.35), 0.01),
            box((1.44, 0.20, 0.42), (0, 0.76, 0.66), 0.05),  # dashboard
            box((0.22, 0.24, 1.3), (0, 0.42, -0.05), 0.04),  # tunnel
            box((0.36, 0.09, 0.16), (DRIVER, 0.875, 0.53), 0.03),  # dials
            box((1.10, 0.03, 0.62), (0, 0.885, -1.42), 0.01),  # rear shelf
            _steering_wheel(),
        ),
    )
    yield "fabric", join(*_seat(DRIVER), *_seat(PASSENGER), *_bench())
    yield (
        "steel",
        box((0.24, 0.11, 0.012), (0, 0.855, 0.452), 0.004, tilt=0.2),
    )  # screen


def _lining(skin: Mesh, windows: np.ndarray) -> Mesh:
    """The inside of the skin, wherever there is no glass."""
    y, z = skin.vertices[:, 1], skin.vertices[:, 2]
    cabin = np.minimum.reduce([windows - 0.004, y - FLOOR, 0.98 - z, z + 1.72])
    return keep(skin, cabin).moved(-0.035)


def _seat(x: float) -> Iterator[Mesh]:
    yield cushion((0.50, 0.17, 0.52), (x, 0.42, 0.02), tilt=0.08)
    yield cushion((0.48, 0.60, 0.15), (x, 0.72, -0.30), tilt=0.30)
    yield cushion((0.26, 0.18, 0.10), (x, 1.065, -0.42), tilt=0.25)
    for side in (-1, 1):
        yield cushion((0.09, 0.50, 0.21), (x + side * 0.21, 0.70, -0.25), tilt=0.30)


def _bench() -> Iterator[Mesh]:
    for x in (DRIVER, PASSENGER):
        yield cushion((0.54, 0.16, 0.42), (x, 0.44, -0.80))
        yield cushion((0.54, 0.46, 0.13), (x, 0.70, -1.04), tilt=0.35)


def _steering_wheel() -> Mesh:
    ring = [
        (0.17 + 0.015 * math.cos(a), 0.015 * math.sin(a))
        for a in np.linspace(0, 2 * math.pi, 13)
    ]
    wheel = join(
        lathe(ring, 48, 180),
        lathe([(0.0, 0.02), (0.045, 0.015), (0.05, -0.02), (0.0, -0.03)], 24),
    )
    spokes = join(
        *(box((0.02, 0.32, 0.03), (0, 0, 0), 0.006, tilt=t) for t in (0.0, math.pi / 2))
    )
    tilt = 0.45  # its axis points to the chest of the driver
    axis = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]])  # x becomes backwards
    lean = np.array(
        [
            [1, 0, 0],
            [0, math.cos(tilt), -math.sin(tilt)],
            [0, math.sin(tilt), math.cos(tilt)],
        ]
    )
    turn = (lean @ axis).T
    both = join(wheel, spokes)
    return Mesh(
        both.vertices @ turn + np.array([DRIVER, 0.80, 0.36]),
        both.normals @ turn,
        both.faces,
    )
