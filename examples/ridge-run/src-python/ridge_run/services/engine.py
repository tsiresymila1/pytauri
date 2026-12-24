"""The sound of a six-cylinder engine, computed: gas pulses in a resonating exhaust.

The game plays loops recorded at fixed speeds and glides from one to the next. Here each
loop holds a whole number of engine cycles, and every filter is circular: it has no seam.
"""

import numpy as np
from numpy.typing import NDArray

Signal = NDArray[np.floating]

RATE = 32_000
SECONDS = 1.6
SPEEDS = (850, 1500, 2300, 3200, 4200, 5300, 6400, 7600)  # rpm
CYLINDERS = 6
LEVEL = 0.16  # RMS of every loop: the game sets the volumes

# resonances of the exhaust and the body: Hz, width in Hz, strength
COAST = ((82, 38, 1.0), (165, 60, 0.75), (340, 120, 0.35), (720, 300, 0.35))
PULL = (
    (88, 42, 1.0),
    (178, 65, 0.95),
    (365, 130, 0.75),
    (790, 320, 0.8),
    (1650, 800, 0.6),
    (3100, 1700, 0.3),
)


def loops() -> dict[tuple[int, bool], Signal]:
    """By speed, foot off the throttle and foot down."""
    return {(rpm, pull): loop(rpm, pull) for rpm in SPEEDS for pull in (False, True)}


def pack() -> bytes:
    """Little endian: uint32 [rate, speeds], then per speed uint32 [rpm, samples] and the
    int16 samples off the throttle, then on it."""
    parts = [np.array([RATE, len(SPEEDS)], "<u4").tobytes()]
    for rpm in SPEEDS:
        off, on = loop(rpm, pull=False), loop(rpm, pull=True)
        parts.append(np.array([rpm, len(off)], "<u4").tobytes())
        parts += [np.round(s * 32767).astype("<i2").tobytes() for s in (off, on)]
    return b"".join(parts)


def loop(rpm: int, pull: bool) -> Signal:
    rng = np.random.default_rng([rpm, pull])
    cycle = 120 / rpm  # seconds: two turns, each cylinder fires once
    cycles = max(4, round(SECONDS / cycle))
    n = round(cycles * cycle * RATE)
    pulses = _pulses(rng, n, cycles, pull)
    hiss = np.convolve(rng.normal(size=n), [0.5, 0.5], "same")
    # the gas rushes out with each pulse, and makes most of its noise then
    source = pulses + hiss * np.abs(pulses) * (0.55 if pull else 0.25)
    sound = _filter(source, _exhaust(n, pull))
    drive = 1.9 if pull else 0.8
    sound = np.tanh(sound / sound.std() * drive * 0.55)
    sound = _filter(sound, _open_air(n))
    return np.clip(sound * LEVEL / sound.std(), -1, 1)


def _pulses(rng: np.random.Generator, n: int, cycles: int, pull: bool) -> Signal:
    """One pulse per firing. No two cylinders are alike, no two firings either."""
    count = cycles * CYLINDERS
    each = n / count
    cylinder = np.tile(1 + rng.normal(0, 0.10, CYLINDERS), cycles)
    firing = 1 + rng.normal(
        0, 0.06 if pull else 0.22, count
    )  # it burns badly off the throttle
    late = rng.normal(0, 0.012 if pull else 0.03, count) * each
    out = np.zeros(n)
    rise, fall = (0.0004, 0.0032) if pull else (0.0011, 0.0048)  # seconds
    length = min(n, round(8 * fall * RATE))
    t = np.arange(length) / RATE
    shape = (1 - np.exp(-t / rise)) * np.exp(-t / fall)
    for k in range(count):
        at = round(k * each + late[k])
        out[np.arange(at, at + length) % n] += shape * cylinder[k] * firing[k]
    return out - out.mean()


def _exhaust(n: int, pull: bool) -> NDArray[np.complexfloating]:
    f = np.fft.rfftfreq(n, 1 / RATE)
    s = 1j * f
    body = sum(
        (
            gain * s * width / (centre**2 + s**2 + s * width)
            for centre, width, gain in (PULL if pull else COAST)
        ),
        np.zeros(len(f), complex),
    )
    # a pipe of 1.9 m, and a shorter one from the silencer: the wave comes back reversed
    pipes = np.ones(len(f), complex)
    for metres, reflection in ((1.9, 0.5), (0.62, 0.32)):
        damping = reflection * np.exp(-f / 2600)
        pipes /= 1 + damping * np.exp(
            -2j * np.pi * f * 2 * metres / 480
        )  # 480 m/s in hot gas
    return (body + (0.10 if pull else 0.03)) * pipes


def _open_air(n: int) -> Signal:
    """Little under 60 Hz, more in the middle, where small speakers are; less at the top."""
    f = np.fft.rfftfreq(n, 1 / RATE)
    low = f**2 / (f**2 + 60.0**2)
    middle = np.sqrt((1 + (f / 260) ** 2) / (1 + (f / 1900) ** 2))
    return low * middle / np.sqrt(1 + (f / 6500) ** 4)


def _filter(signal: Signal, response: NDArray) -> Signal:
    return np.fft.irfft(np.fft.rfft(signal) * response, len(signal))
