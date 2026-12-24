"""A wheel around the x axis, its face towards +x; and the caliper, which does not turn."""

import math
from collections.abc import Iterator

from mesh import Mesh, join
from primitives import beam, box, lathe, turned

RADIUS = 0.33
RIM = 0.238  # where the tyre starts
SPOKES = 5  # pairs

Part = tuple[str, Mesh]


def parts() -> Iterator[Part]:
    yield "rubber", _tyre()
    yield "alloy", join(_barrel(), _hub(), *_spokes())
    yield (
        "steel",
        lathe(
            [
                (0.05, -0.012),
                (0.05, 0.02),
                (0.085, 0.02),
                (0.085, 0.004),
                (0.172, 0.004),
                (0.172, -0.02),
                (0.05, -0.02),
            ]
        ),
    )
    yield "plastic", lathe([(0.0, 0.083), (0.022, 0.083), (0.026, 0.078)], 24)


def caliper() -> Mesh:
    """Behind the axle, around the disc."""
    return turned(box((0.075, 0.075, 0.17), (0.0, 0.155, 0), 0.016), -math.pi / 2)


def _tyre() -> Mesh:
    r, half = RADIUS, 0.112
    shoulder = [
        (RIM - 0.005, half - 0.018),
        (RIM + 0.012, half - 0.002),
        (RIM + 0.045, half + 0.004),
        (r - 0.035, half),
        (r - 0.012, half - 0.012),
        (r - 0.002, half - 0.034),
    ]
    tread = []
    for groove in (0.048, 0.0, -0.048):
        tread += [
            (r, groove + 0.006),
            (r - 0.008, groove + 0.004),
            (r - 0.008, groove - 0.004),
            (r, groove - 0.006),
        ]
    return lathe(
        [*shoulder, *tread, *((radius, -x) for radius, x in reversed(shoulder))], 72, 40
    )


def _barrel() -> Mesh:
    """From the inside edge to the lip."""
    return lathe(
        [
            (RIM, -0.098),
            (RIM - 0.012, -0.085),
            (RIM - 0.022, -0.04),
            (RIM - 0.024, 0.055),
            (RIM - 0.014, 0.085),
            (RIM + 0.002, 0.1),
            (RIM + 0.005, 0.094),
        ],
        72,
    )


def _hub() -> Mesh:
    return lathe(
        [(0.0, 0.074), (0.034, 0.078), (0.056, 0.07), (0.06, 0.03), (0.04, 0.02)], 40
    )


def _spokes() -> Iterator[Mesh]:
    for i in range(SPOKES * 2):
        pair, side = divmod(i, 2)
        lean = 0.2 if side else -0.2
        near, far = 0.045, RIM - 0.018
        spoke = beam(
            (0.062, near, lean * 0.02),
            (0.078, far * math.cos(lean), far * math.sin(lean)),
            (0.030, 0.040),
            (0.024, 0.034),
            0.006,
        )
        yield turned(spoke, pair * 2 * math.pi / SPOKES)
