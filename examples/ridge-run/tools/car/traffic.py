"""The other vehicles: lighter than the player's car, one mesh per material to be instanced."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import shape
from mesh import Mesh, join, keep, rim, split
from outlines import Outline, beyond, circle, rounded
from primitives import box, lathe, mirrored, placed

Part = tuple[str, Mesh]
RADIUS = 0.33
SIDES = beyond(0, 0.55)


@dataclass
class Model:
    sections: list[tuple[float, ...]]
    tail: list[tuple[float, float]]
    nose: list[tuple[float, float]]
    axles: tuple[float, float]
    windows: Sequence[Outline]
    front_lamps: Outline
    rear_lamps: Outline
    track: float


def _taller(section: tuple[float, ...]) -> tuple[float, ...]:
    """The player's coupe with the roof of a family car: only what is above the shoulder."""
    z, *rest = section
    cabin = max(0.0, 1 - abs(z + 0.35) / 1.6) * 0.17
    return (z, *rest[:-3], rest[-3], rest[-2] + cabin, rest[-1] + cabin)


# fmt: off
SALOON = Model(
    sections=[_taller(s) for s in shape.SECTIONS], tail=shape.TAIL, nose=shape.NOSE, axles=(1.32, -1.32), track=0.79,
    windows=(
        rounded([(-0.7, 0.97), (0.64, 0.88), (0.53, 0.20), (-0.7, 0.16)], 0.03, "top", beyond(1, 0.6)),
        rounded([(-0.7, -0.95), (0.50, -0.98), (0.45, -1.58), (-0.7, -1.64)], 0.04, "top", beyond(1, 0.6)),
        rounded([(0.66, 0.92), (0.16, 1.26), (-0.35, 1.33), (-0.95, 1.24), (-1.30, 1.04), (-1.2, 0.98), (-0.3, 0.95)], 0.03, "side", SIDES),
    ),
    front_lamps=rounded([(0.40, 0.555), (0.95, 0.58), (0.95, 0.655), (0.42, 0.62)], 0.015, "front", beyond(2, 1.72)),
    rear_lamps=rounded([(0.45, 0.74), (0.95, 0.74), (0.95, 0.85), (0.45, 0.83)], 0.015, "front", beyond(2, -1.86)),
)
VAN = Model(
    sections=[
        (-2.40, .32, .72,  .88, .50,  .92, .80,  .92, 1.15,  .90, 1.25,  .76, 1.96, 2.00),
        (-2.25, .27, .78,  .93, .45,  .96, .75,  .95, 1.15,  .93, 1.25,  .81, 2.04, 2.09),
        (-1.50, .25, .82,  .94, .42,  .97, .72,  .96, 1.12,  .94, 1.22,  .83, 2.07, 2.13),
        (0.00, .25, .82,  .94, .42,  .97, .72,  .96, 1.12,  .94, 1.22,  .83, 2.07, 2.13),
        (0.70, .25, .82,  .94, .42,  .97, .72,  .96, 1.12,  .93, 1.22,  .80, 2.02, 2.08),
        (1.15, .25, .82,  .94, .42,  .97, .72,  .95, 1.10,  .92, 1.20,  .77, 1.78, 1.85),
        (1.65, .25, .82,  .94, .42,  .96, .70,  .94, 1.04,  .88, 1.14,  .72, 1.30, 1.36),
        (1.95, .26, .80,  .91, .42,  .93, .66,  .90, .96,  .80, 1.03,  .50, 1.10, 1.12),
        (2.25, .28, .74,  .85, .42,  .86, .60,  .81, .82,  .68, .87,  .40, .90, .91),
    ],
    tail=[(-2.47, 0.0), (-2.465, 0.6), (-2.45, 0.95)], nose=[(2.33, 0.88), (2.38, 0.5), (2.39, 0.0)], axles=(1.55, -1.45), track=0.82,
    windows=(
        rounded([(-0.7, 1.66), (0.74, 1.56), (0.70, 0.98), (-0.7, 0.92)], 0.04, "top", beyond(1, 1.05)),
        rounded([(1.45, 1.25), (1.02, 1.82), (0.25, 1.86), (0.25, 1.25)], 0.04, "side", SIDES),
        rounded([(0.10, 1.28), (0.70, 1.28), (0.64, 1.80), (0.10, 1.80)], 0.04, "front", beyond(2, -2.1)),
    ),
    front_lamps=rounded([(0.45, 0.66), (0.98, 0.70), (0.98, 0.84), (0.50, 0.78)], 0.02, "front", beyond(2, 1.95)),
    rear_lamps=rounded([(0.80, 0.72), (1.0, 0.72), (1.0, 1.10), (0.84, 1.10)], 0.02, "front", beyond(2, -2.2)),
)
# fmt: on


def parts(model: Model) -> Iterator[Part]:
    skin = shape.skin(2, model.sections, model.tail, model.nose, relief=False)
    for z in model.axles:
        skin = split(skin, circle(z, RADIUS, 0.40, SIDES))[1]
    for outline in model.windows:
        glass, skin = split(skin, outline)
        yield "gloss", glass
    for name, outline in (
        ("headlight", model.front_lamps),
        ("taillight", model.rear_lamps),
    ):
        lamp, skin = split(skin, outline)
        yield name, lamp
    under, skin = split(skin, lambda p: p[:, 1] - 0.32)
    yield "plastic", under
    yield "paint", join(skin, rim(skin, 0.03))
    front, rear = model.axles
    # seen through the wheel arches
    yield (
        "plastic",
        box((1.1, 0.34, front - rear + 0.7), (0, 0.47, (front + rear) / 2), 0.0),
    )
    yield "plate", box((0.50, 0.11, 0.01), (0, 0.55, model.tail[0][0] - 0.004), 0.0)
    for z in model.axles:
        well = placed(
            lathe([(0.0, 0.55), (0.40, 0.55), (0.40, 0.88)], 20), (0, RADIUS, z)
        )
        well = keep(well, well.vertices[:, 1] - 0.34)
        yield "plastic", join(well, mirrored(well))


def wheel() -> Iterator[Part]:
    r = RADIUS
    tyre = [(0.21, 0.09), (0.25, 0.105), (r - 0.02, 0.1), (r, 0.07)]
    tyre += [(radius, -x) for radius, x in reversed(tyre)]
    yield "rubber", lathe(tyre, 28, 50)
    rim = [(0.0, 0.06), (0.06, 0.07), (0.16, 0.045), (0.205, 0.085), (0.215, 0.085)]
    yield "alloy", lathe(rim, 10, 20)
