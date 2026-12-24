"""The body: the skin cut into panels, windows, lamps and vents, each with real depth."""

from collections.abc import Iterator

import livery
import numpy as np
from mesh import Mesh, join, refined, rim, split
from outlines import Outline, circle
from panels import (
    BONNET,
    BOOT,
    CHEEK,
    DIFFUSER,
    DOOR,
    FRONT_BUMPER,
    HANDLE,
    HEADLAMP,
    HEADLINE,
    MOUTH,
    PLATE,
    REAR_BUMPER,
    REAR_CORNER,
    REAR_WINDOW,
    SIDE_WINDOW,
    SIDES,
    SILL_STRIPE,
    TAILLAMP,
    WINDSCREEN,
)

AXLES = (1.32, -1.32)
AXLE_HEIGHT = 0.33
GAP = 0.005  # between two panels
FOLD = 0.03  # how deep the edge of a panel goes

Part = tuple[str, Mesh]  # name of the material, shape


def skirt(p: np.ndarray) -> np.ndarray:
    """The paint, above bare plastic; higher at the nose."""
    return 0.245 + 0.035 * np.clip((p[:, 2] - 1.75) / 0.12, 0, 1) - p[:, 1]


def outside_windows(points: np.ndarray) -> np.ndarray:
    """Metres to the nearest glass."""
    return np.minimum.reduce(
        [o(points) for o in (WINDSCREEN, REAR_WINDOW, SIDE_WINDOW)]
    )


def parts(skin: Mesh) -> Iterator[Part]:
    for z in AXLES:
        skin = split(skin, circle(z, AXLE_HEIGHT, 0.385, SIDES))[1]
    skin = split(skin, REAR_CORNER)[1]
    skin, under = split(skin, skirt)
    yield "plastic", join(under, rim(under, 0.02))

    skin, windows = _windows(skin)
    yield from windows
    skin, lamps = _lamps(skin)
    yield from lamps
    skin, vents = _vents(skin)
    yield from vents
    stripe, skin = split(skin, SILL_STRIPE)
    yield "yellow", stripe
    for outline in (BONNET, BOOT, DOOR, FRONT_BUMPER, REAR_BUMPER):
        panel, skin = split(skin, outline, GAP)
        edge = rim(panel, FOLD)
        panel, badges = _livery(panel, outline)
        yield from badges
        yield "paint", join(panel, edge)
    yield "paint", _folded(skin)


def _livery(panel: Mesh, outline: Outline) -> tuple[Mesh, list[Part]]:
    if outline is BONNET:
        return livery.badge(panel, livery.bonnet)
    if outline is BOOT:
        return livery.badge(panel, livery.boot, radius=livery.SMALL_DISC)
    if outline is not DOOR:
        return panel, []
    panel, left = livery.badge(panel, livery.left_door, lambda p: -p[:, 0])
    panel, right = livery.badge(panel, livery.right_door, lambda p: p[:, 0])
    return panel, left + right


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
    strip, housing = split(refined(front.moved(-0.035)), HEADLINE)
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
