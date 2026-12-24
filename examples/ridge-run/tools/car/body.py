"""The body: the skin cut into panels, windows, lamps and vents, each with real depth."""

from collections.abc import Iterator

import numpy as np
from mesh import Mesh, join, refined, rim, split
from outlines import beyond, circle, rounded

AXLES = (1.32, -1.32)
AXLE_HEIGHT = 0.33
GAP = 0.005  # between two panels
FOLD = 0.03  # how deep the edge of a panel goes

FRONT, REAR = beyond(2, 1.2), beyond(2, -1.4)
SIDES, ABOVE = beyond(0, 0.55), beyond(1, 0.6)

Part = tuple[str, Mesh]  # name of the material, shape

WINDSCREEN = rounded(
    [(-0.7, 0.99), (0, 0.99), (0.640, 0.90), (0.535, 0.16), (0, 0.115), (-0.7, 0.115)],
    0.03,
    "top",
    ABOVE,
)
REAR_WINDOW = rounded(
    [
        (-0.7, -0.62),
        (0, -0.62),
        (0.515, -0.66),
        (0.445, -1.60),
        (0, -1.66),
        (-0.7, -1.66),
    ],
    0.04,
    "top",
    ABOVE,
)
SIDE_WINDOW = rounded(
    [(0.70, 0.905), (0.18, 1.185), (-0.35, 1.222), (-0.85, 1.165), (-1.22, 1.06), (-1.10, 0.975), (-0.3, 0.95)],
    0.02, "side", SIDES,
)  # fmt: skip
DOOR = rounded(
    [
        (0.80, 0.24),
        (0.86, 0.62),
        (0.80, 1.4),
        (-0.56, 1.4),
        (-0.60, 0.62),
        (-0.44, 0.24),
    ],
    0.05,
    "side",
    SIDES,
)
BONNET = rounded(
    [(-0.7, 1.03), (0.66, 0.97), (0.60, 1.60), (0.47, 1.93), (-0.47, 1.99)],
    0.05,
    "top",
    ABOVE,
)
BOOT = rounded(
    [(-0.7, -1.72), (0.55, -1.69), (0.60, -1.98), (0.57, -2.3), (-0.7, -2.3)],
    0.03,
    "top",
    beyond(1, 0.88),
)
HEADLAMP = rounded(
    [
        (0.36, 0.565),
        (0.60, 0.560),
        (0.95, 0.590),
        (0.95, 0.655),
        (0.62, 0.635),
        (0.37, 0.605),
    ],
    0.012,
    "front",
    beyond(2, 1.72),
)
HEADLINE = rounded(
    [
        (0.385, 0.574),
        (0.60, 0.569),
        (0.94, 0.597),
        (0.94, 0.607),
        (0.60, 0.581),
        (0.385, 0.587),
    ],
    0.003,
    "front",
    beyond(2, 1.72),
)
MOUTH = rounded(
    [(-0.6, 0.285), (0.50, 0.285), (0.56, 0.33), (0.50, 0.435), (-0.6, 0.455)],
    0.025,
    "front",
    FRONT,
)
CHEEK = rounded(
    [(0.615, 0.29), (0.72, 0.30), (0.75, 0.42), (0.635, 0.43)],
    0.018,
    "front",
    beyond(2, 1.85),
)
TAILLAMP = rounded(
    [(-0.9, 0.770), (0.95, 0.755), (0.95, 0.835), (-0.9, 0.822)],
    0.012,
    "front",
    beyond(2, -1.86),
)
PLATE = rounded(
    [(-0.4, 0.505), (0.275, 0.505), (0.295, 0.665), (-0.4, 0.665)], 0.015, "front", REAR
)
DIFFUSER = rounded(
    [(-0.9, 0.0), (0.64, 0.0), (0.57, 0.445), (-0.9, 0.455)],
    0.03,
    "front",
    beyond(2, -1.72),
)
HANDLE = rounded(
    [(-0.30, 0.772), (-0.30, 0.800), (-0.47, 0.806), (-0.47, 0.778)],
    0.012,
    "side",
    SIDES,
)
SKIRT = beyond(1, 0.245)  # above it: paint; under it: bare plastic


def outside_windows(points: np.ndarray) -> np.ndarray:
    """Metres to the nearest glass."""
    return np.minimum.reduce(
        [o(points) for o in (WINDSCREEN, REAR_WINDOW, SIDE_WINDOW)]
    )


def parts(skin: Mesh) -> Iterator[Part]:
    for z in AXLES:
        skin = split(skin, circle(z, AXLE_HEIGHT, 0.385, SIDES))[1]
    skin, under = split(skin, SKIRT)
    yield "plastic", join(under, rim(under, 0.02))

    skin, windows = _windows(skin)
    yield from windows
    skin, lamps = _lamps(skin)
    yield from lamps
    skin, vents = _vents(skin)
    yield from vents
    for outline in (BONNET, BOOT, DOOR):
        panel, skin = split(skin, outline, GAP)
        yield "paint", _folded(panel)
    yield "paint", _folded(skin)


def _folded(panel: Mesh) -> Mesh:
    return join(panel, rim(panel, FOLD))


def _windows(skin: Mesh) -> tuple[Mesh, list[Part]]:
    parts: list[Part] = []
    for outline in (WINDSCREEN, REAR_WINDOW, SIDE_WINDOW):
        opening, skin = split(skin, outline)
        # a black band around the glass, printed on it like on a real one
        glass, band = split(opening, lambda p, o=outline: o(p) + 0.016)
        parts += [("glass", glass.moved(-0.004)), ("gloss", band.moved(-0.004))]
    return skin, parts


def _lamps(skin: Mesh) -> tuple[Mesh, list[Part]]:
    front, skin = split(skin, HEADLAMP, 0.003)
    strip, housing = split(refined(refined(front.moved(-0.035))), HEADLINE)
    rear, skin = split(skin, TAILLAMP, 0.003)
    band = refined(rear.moved(-0.012))
    line, around = split(band, lambda p: TAILLAMP(p) + 0.024)
    return skin, [
        ("lens", front), ("headlight", strip), ("gloss", join(housing, rim(front, 0.036))),
        ("lens", rear), ("taillight", line.moved(0.004)), ("red_lens", join(around, rim(rear, 0.013))),
    ]  # fmt: skip


def _vents(skin: Mesh) -> tuple[Mesh, list[Part]]:
    parts: list[Part] = []
    for outline, depth in (
        (MOUTH, 0.09),
        (CHEEK, 0.05),
        (DIFFUSER, 0.05),
        (HANDLE, 0.018),
    ):
        hole, skin = split(skin, outline)
        floor = "gloss" if outline is HANDLE else "plastic"
        parts.append((floor, join(hole.moved(-depth), rim(hole, depth))))
    plate, skin = split(skin, PLATE)
    parts.append(("gloss", join(plate.moved(-0.015), rim(plate, 0.015))))
    return skin, parts
