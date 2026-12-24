"""The cabin around the driver: lining, doors, seats. The dashboard has its own file."""

from collections.abc import Iterator

import numpy as np
from mesh import Mesh, join, keep, mirrored, refined, rim, split
from outlines import Outline
from primitives import beam, box, cushion, lathe, placed
from tubes import tube

DRIVER, PASSENGER = 0.36, -0.36  # x of the seats
FLOOR = 0.27
INSIDE = 0.034  # metres between the paint and the lining

Part = tuple[str, Mesh]


def parts(skin: Mesh, windows: Outline) -> Iterator[Part]:
    """`windows`: how far a point is outside the glass."""
    lining = _lining(skin, windows)
    roof, sides = split(lining, lambda p: 1.13 - p[:, 1])
    yield "headliner", roof
    yield "leather", sides
    # from the lining to the glass: hides the folded edge of the paint
    yield "leather", rim(lining, -INSIDE + 0.004)
    yield "leather", _pillars()
    yield "carpet", box((1.56, 0.05, 2.5), (0, FLOOR, -0.35), 0.01)
    yield "carpet", box((1.10, 0.03, 0.62), (0, 0.885, -1.42), 0.01)  # rear shelf
    for x in (DRIVER, PASSENGER):
        yield "headliner", cushion((0.34, 0.014, 0.10), (x, 1.176, 0.035), tilt=0.0)
        yield from _seat(x)
    yield from _bench()
    yield from _doors()


def _lining(skin: Mesh, windows: Outline) -> Mesh:
    """The inside of the skin, wherever there is no glass."""

    def cabin(p: np.ndarray, margin: float) -> np.ndarray:
        return np.minimum.reduce(
            [windows(p) + margin, p[:, 1] - FLOOR, 1.02 - p[:, 2], p[:, 2] + 1.72]
        )

    # cut roughly, then finely: the pillars are thinner than the triangles of the skin
    rough = refined(keep(skin, cabin(skin.vertices, 0.06)))
    return keep(rough, cabin(rough.vertices, 0.012)).moved(-INSIDE)


def _pillars() -> Mesh:
    """From the dashboard to the roof, on each side of the windscreen."""
    path = [
        (0.668, 0.850, 0.955), (0.650, 0.888, 0.885), (0.626, 0.938, 0.790), (0.600, 1.010, 0.655),
        (0.578, 1.085, 0.490), (0.562, 1.150, 0.330), (0.552, 1.190, 0.200), (0.549, 1.206, 0.090), (0.549, 1.212, -0.060),
    ]  # fmt: skip
    inwards = np.array([-0.024, -0.020, -0.028])
    left = tube(
        np.array(path) + inwards, [(0.038, 0.017)] * len(path), (0.55, 0.35, 0.75), 14
    )
    return join(left, mirrored(left))


def _doors() -> Iterator[Part]:
    """The left one, then the same on the right."""
    x = 0.795
    left: list[Part] = [
        ("cloth", cushion((0.05, 0.20, 0.92), (x + 0.015, 0.735, 0.08))),
        ("leather", cushion((0.105, 0.055, 0.62), (x - 0.012, 0.640, 0.02))),  # armrest
        ("leather", cushion((0.06, 0.22, 0.95), (x + 0.015, 0.45, 0.08))),
        ("trim", box((0.012, 0.022, 0.90), (x - 0.014, 0.847, 0.08), 0.004)),
        (
            "chrome",
            beam(
                (x - 0.032, 0.800, 0.36),
                (x - 0.032, 0.796, 0.26),
                (0.008, 0.016),
                soft=0.003,
            ),
        ),
        ("gloss", box((0.045, 0.008, 0.11), (x - 0.02, 0.669, 0.17), 0.002)),
        (
            "steel",
            lathe(
                [
                    (0.0, x - 0.022),
                    (0.072, x - 0.020),
                    (0.078, x - 0.010),
                    (0.078, x + 0.01),
                ],
                28,
            ),
        ),
    ]
    for look, mesh in left:
        # the speaker is turned around the x axis: it still has to go low and far
        there = placed(mesh, (0, 0.45, 0.44)) if look == "steel" else mesh
        yield look, join(there, mirrored(there))


def _seat(x: float) -> Iterator[Part]:
    yield "leather", cushion((0.50, 0.17, 0.52), (x, 0.42, 0.02), tilt=0.08)
    yield "leather", cushion((0.48, 0.62, 0.15), (x, 0.72, -0.30), tilt=0.30)
    yield "leather", cushion((0.26, 0.18, 0.10), (x, 1.050, -0.43), tilt=0.25)
    yield "cloth", cushion((0.29, 0.06, 0.44), (x, 0.485, 0.03), tilt=0.08)
    yield "cloth", cushion((0.27, 0.50, 0.06), (x, 0.725, -0.243), tilt=0.30)
    for side in (-1, 1):
        yield (
            "leather",
            cushion((0.09, 0.52, 0.21), (x + side * 0.205, 0.70, -0.25), tilt=0.30),
        )
        yield (
            "leather",
            cushion((0.09, 0.13, 0.48), (x + side * 0.215, 0.475, 0.03), tilt=0.08),
        )
        edge = [
            (x + side * 0.137, 0.50 + 0.47 * t, -0.150 - 0.147 * t)
            for t in np.linspace(0, 1, 7)
        ]
        yield "stitch", tube(edge, [0.0035] * 7, (1, 0, 0), 6)
        yield (
            "chrome",
            tube(
                [(x + side * 0.05, 0.94, -0.40), (x + side * 0.05, 1.02, -0.425)],
                [0.006] * 2,
                (1, 0, 0),
                8,
            ),
        )


def _bench() -> Iterator[Part]:
    for x in (DRIVER, PASSENGER):
        yield "leather", cushion((0.56, 0.16, 0.42), (x, 0.44, -0.80))
        yield "leather", cushion((0.56, 0.46, 0.13), (x, 0.70, -1.04), tilt=0.35)
        yield "cloth", cushion((0.34, 0.36, 0.05), (x, 0.71, -0.975), tilt=0.35)
