"""The steering wheel, in the plane of x and y, its z axis towards the driver."""

import math
from collections.abc import Iterator

import numpy as np
from hands import RIM, hands
from livery import badge
from mesh import Mesh, join, refined, split
from primitives import beam, box
from tubes import tube

RADIUS = 0.172
FLAT = -0.142  # the bottom is cut straight there

Part = tuple[str, Mesh]


def parts() -> Iterator[Part]:
    around = np.linspace(0, 2 * math.pi, 73)
    path = [_rim(a) for a in around]
    # thicker where the hands are
    thick = [RIM * (1 + 0.10 * abs(math.cos(a)) ** 6) for a in around]
    yield "leather", tube(path, thick, (0, 0, 1), 14, closed=True)
    top = np.linspace(math.pi / 2 - 0.09, math.pi / 2 + 0.09, 6)
    yield "stitch", tube([_rim(a) for a in top], [RIM * 1.035] * 6, (0, 0, 1), 14)
    yield (
        "steel",
        join(
            *(
                beam(
                    (s * 0.045, 0.006, 0.004),
                    (s * (RADIUS - 0.008), 0.004, 0.0),
                    (0.012, 0.034),
                    (0.010, 0.026),
                    0.004,
                )
                for s in (1, -1)
            ),
            *(
                beam(
                    (s * 0.017, -0.04, 0.004),
                    (s * 0.030, FLAT + 0.006, 0.0),
                    (0.014, 0.012),
                    (0.012, 0.010),
                    0.003,
                )
                for s in (1, -1)
            ),
        ),
    )
    pad = box((0.118, 0.092, 0.036), (0, -0.002, 0.014), 0.016)
    face, pad = split(pad, lambda p: 0.0315 - p[:, 2])
    for _ in range(5):  # fine enough for the logo
        face = refined(face)
    face, logo = badge(face, lambda p: np.stack([p[:, 0], -p[:, 1]], 1), radius=0.023)
    yield "leather", join(pad, face)
    yield from logo
    # what a thumb reaches: buttons on the spokes, and the paddles behind
    yield (
        "gloss",
        join(
            *(
                box((0.034, 0.018, 0.006), (s * 0.088, 0.008, 0.012), 0.004)
                for s in (1, -1)
            )
        ),
    )
    yield (
        "gloss",
        join(
            *(
                beam(
                    (s * 0.075, 0.02, -0.030),
                    (s * 0.118, 0.055, -0.034),
                    (0.004, 0.028),
                    soft=0.0015,
                )
                for s in (1, -1)
            )
        ),
    )
    yield (
        "plastic",
        beam((0, -0.01, 0), (0, -0.01, -0.16), (0.075, 0.07), (0.09, 0.09), 0.02),
    )
    yield from hands(RADIUS)


def _rim(angle: float) -> tuple[float, float, float]:
    y = RADIUS * math.sin(angle)
    below = FLAT - y  # rounded where the circle meets the straight part
    y += 0.5 * (below + math.sqrt(below**2 + 0.012**2))
    return (RADIUS * math.cos(angle), y, 0.0)
