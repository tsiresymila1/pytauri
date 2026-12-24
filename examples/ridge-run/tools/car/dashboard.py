"""What is in front of the driver: dashboard, dials, screen, vents, console."""

import math
from collections.abc import Iterator

import numpy as np
from mesh import Mesh, join, refined, smooth_normals, split
from primitives import beam, box, cushion, lathe, placed
from tubes import tube

DRIVER = 0.36
WIDE = 0.775  # half width
FACE = 0.535  # z, where vents and screen are

Part = tuple[str, Mesh]

# from the bottom of the windscreen to the floor: z, y
PROFILE = (
    (None, 0.862), (0.80, 0.874), (0.66, 0.878), (0.575, 0.872), (0.545, 0.858), (0.536, 0.835),
    (0.540, 0.800), (0.546, 0.765), (0.556, 0.725), (0.585, 0.680), (0.60, 0.60), (0.64, 0.50), (0.74, 0.40), (0.90, 0.28),
)  # fmt: skip


def parts() -> Iterator[Part]:
    board = refined(_board())
    band, board = split(
        board, lambda p: np.abs(p[:, 1] - 0.787) - 0.020 + np.where(p[:, 2] > 0.6, 1, 0)
    )
    yield "leather", board
    yield "trim", band
    for y, z in ((0.8745, 0.565), (0.7655, 0.5435)):  # seams
        yield (
            "stitch",
            tube(
                [(x, y - 0.004 * x * x, z) for x in np.linspace(-0.73, 0.73, 24)],
                [0.0013] * 24,
                (0, 1, 0),
                5,
            ),
        )
    yield from _dials()
    yield from _screen()
    yield from _vents()
    yield from _console()


def _board() -> Mesh:
    """The profile, drawn across the car; its front edge follows the glass."""
    across = np.linspace(-WIDE, WIDE, 29)
    rows = len(PROFILE)
    vertices = np.array(
        [
            (
                (z if z is not None else 1.0 - 0.21 * x * x),
                y - 0.035 * x * x * (i < 5),
                x,
            )
            for i, (z, y) in enumerate(PROFILE)
            for x in across
        ]
    )[:, [2, 1, 0]]
    n = len(across)
    faces = [
        f
        for r in range(rows - 1)
        for c in range(n - 1)
        for a in [r * n + c]
        for f in ((a, a + n, a + 1), (a + 1, a + n, a + n + 1))
    ]
    return Mesh(vertices, smooth_normals(vertices, np.array(faces)), np.array(faces))


def _dials() -> Iterator[Part]:
    """Low enough to be read through the steering wheel. The game draws the needles."""
    x, y, z = DRIVER, 0.800, 0.505
    around = np.linspace(math.pi * 1.06, -math.pi * 0.06, 19)
    hood = [
        (
            x + 0.180 * math.cos(a),
            y + 0.066 * math.copysign(abs(math.sin(a)) ** 0.7, math.sin(a)),
            z - 0.012,
        )
        for a in around
    ]
    yield "leather", tube(hood, [(0.045, 0.0075)] * len(hood), (0, 0, 1), 14)
    yield "gloss", box((0.350, 0.122, 0.05), (x, y, z + 0.029), 0.006, tilt=-0.30)
    yield "dials", _panel((0.322, 0.0995), (x, y, z), 0.30)


def _screen() -> Iterator[Part]:
    yield "gloss", box((0.268, 0.142, 0.010), (0, 0.890, 0.500), 0.005, tilt=-0.18)
    yield "screen", _panel((0.252, 0.126), (0, 0.890, 0.4938), 0.18)
    yield "plastic", box((0.09, 0.07, 0.05), (0, 0.852, 0.535), 0.01)


def _panel(
    size: tuple[float, float], at: tuple[float, float, float], tilt: float
) -> Mesh:
    """A flat rectangle that looks at the back of the car, its top leaning forward."""
    w, h = size[0] / 2, size[1] / 2
    c, s = math.cos(tilt), math.sin(tilt)
    corners = (
        np.array([(x, y * c, y * s) for x, y in ((w, -h), (-w, -h), (-w, h), (w, h))])
        + at
    )
    return Mesh(corners, np.tile([0, s, -c], (4, 1)), np.array([(0, 1, 2), (0, 2, 3)]))


def _vents() -> Iterator[Part]:
    for x, wide in ((0.655, 0.13), (0.075, 0.125), (-0.075, 0.125), (-0.655, 0.13)):
        yield "gloss", box((wide, 0.050, 0.016), (x, 0.787, FACE + 0.004), 0.006)
        yield (
            "steel",
            join(
                *(
                    box(
                        (wide - 0.016, 0.0035, 0.010),
                        (x, 0.787 + dy, FACE - 0.005),
                        0,
                        tilt=0.35,
                    )
                    for dy in (-0.014, -0.005, 0.005, 0.014)
                )
            ),
        )
        yield "stitch", box((0.007, 0.012, 0.008), (x, 0.787, FACE - 0.010), 0.002)
    knobs = [
        placed(
            _backwards(
                lathe([(0.0, 0.016), (0.013, 0.016), (0.015, 0.012), (0.016, 0.0)], 24)
            ),
            (x, 0.727, 0.560),
        )
        for x in (-0.07, 0.0, 0.07)
    ]
    yield "steel", join(*knobs)


def _backwards(mesh: Mesh) -> Mesh:
    """From the x axis to the back of the car."""
    turn = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]])
    return Mesh(mesh.vertices @ turn.T, mesh.normals @ turn.T, mesh.faces)


def _console() -> Iterator[Part]:
    yield "leather", box((0.25, 0.22, 1.10), (0, 0.42, 0.06), 0.035)
    yield "trim", box((0.17, 0.008, 0.46), (0, 0.532, 0.24), 0.003)
    yield "leather", cushion((0.20, 0.085, 0.36), (0, 0.555, -0.27))
    boot = lathe([(0.052, 0.0), (0.043, 0.014), (0.028, 0.034), (0.016, 0.052)], 24)
    up = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    yield (
        "leather",
        placed(
            Mesh(boot.vertices @ up.T, boot.normals @ up.T, boot.faces),
            (0, 0.534, 0.20),
        ),
    )
    yield (
        "chrome",
        tube([(0, 0.575, 0.20), (0, 0.635, 0.188)], [0.006, 0.006], (1, 0, 0), 12),
    )
    yield "leather", cushion((0.044, 0.060, 0.046), (0, 0.660, 0.184))
    yield "stitch", box((0.012, 0.0035, 0.022), (0, 0.6905, 0.184), 0.001)
    yield (
        "gloss",
        join(
            *(
                box((0.022, 0.007, 0.028), (x, 0.538, 0.36), 0.002)
                for x in (-0.05, -0.017, 0.017, 0.05)
            )
        ),
    )
    yield (
        "steel",
        beam((0.085, 0.545, -0.02), (0.085, 0.585, 0.13), (0.018, 0.020), soft=0.006),
    )
