"""Cut a recorded acceleration into loops, one for each speed of the engine.

    ffmpeg -i 141459.ogg -ac 1 -ar 32000 -f s16le drive.raw
    uv run python tools/sound/engine.py drive.raw src/assets/engine.bin

The recording is https://freesound.org/s/141459/ (CC0, by escortmarius): a Ford Escort of 1985,
from inside, foot down through the gears. The engine never holds one speed there: each piece is
stretched so that it does, then the noise between its harmonics is lowered. All the loops start
at the same point of the cycle of the engine, so that two of them add up without beating.
"""

import sys
from pathlib import Path

import numpy as np

RATE = 32_000
FIRINGS = 4  # in a cycle of a four-cylinder: two turns
SECONDS = 1.3
STEP = 256  # samples of a frame when following the engine
# where to cut: seconds, and about how many firings a second there
CUTS = (
    (10.5, 51), (4.6, 77), (1.8, 90), (15.6, 120), (20.7, 142), (22.2, 166), (24.4, 196), (18.75, 214),
)  # fmt: skip
NOISE = (
    0.04,
    0.35,
)  # kept between the harmonics: low, where it trembles; high, where it breathes
BALANCE = 0.75  # 0: as heard in the cabin, 1: every engine speed with the same colour
LEVEL = 0.16  # RMS of every loop: the game sets the volumes


def main(source: str, target: str) -> None:
    drive = np.fromfile(source, "<i2") / 32768
    loops: list[tuple[int, np.ndarray]] = []
    for at, about in CUTS:
        firing, loop = cut(drive, at, about)
        if loops:
            loop = in_step(loop, loops[-1][1], firing, loops[-1][0] / 30)
        loops.append((round(firing * 30), loop))
    parts = [np.array([RATE, len(loops)], "<u4").tobytes()]
    for rpm, loop in loops:
        parts.append(np.array([rpm, len(loop)], "<u4").tobytes())
        parts.append(np.round(np.clip(loop, -1, 1) * 32767).astype("<i2").tobytes())
        print(f"{rpm} rpm, {len(loop) / RATE:.2f} s, peak {np.abs(loop).max():.2f}")
    Path(target).write_bytes(b"".join(parts))


def cut(drive: np.ndarray, at: float, about: float) -> tuple[float, np.ndarray]:
    """A loop around `at` seconds, at one speed: firings a second, and its samples."""
    first = int((at - SECONDS) * RATE)
    piece = drive[first : first + int(2 * SECONDS * RATE)]
    phase = firings(piece, about)
    middle = phase[len(phase) // 2]
    speed = float(np.gradient(phase)[len(phase) // 4 : -len(phase) // 4].mean() * RATE)
    cycles = int(SECONDS * speed / FIRINGS)
    n = round(cycles * FIRINGS / speed * RATE)
    # from a whole number of firings; one cycle more, to melt the end in the start
    start = np.floor(middle - cycles * FIRINGS / 2)
    fade = round(n / cycles)
    wanted = start + np.arange(n + fade) * cycles * FIRINGS / n
    samples = np.interp(wanted, phase, np.arange(len(phase)))
    steady = resample(piece, samples)
    loop, tail = steady[:n], steady[n:]
    ramp = np.linspace(0, 1, fade)
    loop[:fade] = loop[:fade] * ramp + tail * (1 - ramp)
    return speed, clean(loop, cycles)


def firings(piece: np.ndarray, about: float) -> np.ndarray:
    """How many since the start, at each sample: the phase of the strongest harmonic."""
    size = 4096
    f = np.fft.rfftfreq(size * 4, 1 / RATE)
    centres, found, last = [], [], about
    frames = range(0, len(piece) - size, STEP)
    order = sorted(frames, key=lambda i: abs(i + size / 2 - len(piece) / 2))
    speeds: dict[int, float] = {}
    for i in order:  # from the middle, where the speed is known, to both ends
        near = [speeds[j] for j in (i - STEP, i + STEP) if j in speeds]
        last = near[0] if near else about
        spectrum = np.abs(np.fft.rfft(piece[i : i + size] * np.hanning(size), size * 4))
        band = np.abs(f - last) < (4 if near else 12)
        speeds[i] = f[band][spectrum[band].argmax()]
    for i in frames:
        centres.append(i + size / 2)
        found.append(speeds[i])
    fit = np.polynomial.Polynomial.fit(centres, found, 4)
    speed = fit(np.clip(np.arange(len(piece)), centres[0], centres[-1]))
    rough = np.cumsum(speed) / RATE
    # what the fit misses: bring the harmonic down to 0 Hz, and read its phase
    slow = piece * np.exp(-2j * np.pi * rough)
    window = np.hanning(int(RATE * 0.12))
    slow = np.convolve(slow, window / window.sum(), "same")
    return rough + np.unwrap(np.angle(slow)) / (2 * np.pi)


def resample(piece: np.ndarray, at: np.ndarray) -> np.ndarray:
    """The piece between its samples (windowed sinc)."""
    base = np.floor(at).astype(int)
    out = np.zeros(len(at))
    for k in range(-15, 17):
        d = at - (base + k)
        out += (
            piece[np.clip(base + k, 0, len(piece) - 1)]
            * np.sinc(d)
            * np.cos(np.pi * d / 34) ** 2
        )
    return out


def clean(loop: np.ndarray, cycles: int) -> np.ndarray:
    """Lower what is not a harmonic, and give back what the closed cabin took."""
    spectrum = np.fft.rfft(loop)
    f = np.fft.rfftfreq(len(loop), 1 / RATE)
    k = np.arange(len(spectrum))
    off = np.abs(k - np.round(k / cycles) * cycles)
    noise = NOISE[0] + (NOISE[1] - NOISE[0]) * np.clip((f - 700) / 1500, 0, 1)
    spectrum *= np.maximum(noise, off < 0.5)
    # the level around each frequency, over half an octave, brought near to that of an exhaust
    power = np.concatenate([[0], np.cumsum(np.abs(spectrum) ** 2)])
    low, high = (np.clip(k * r, 0, len(k) - 1).astype(int) for r in (0.8, 1.25))
    level = np.sqrt((power[high + 1] - power[low]) / (high + 1 - low)) + 1e-9
    wanted = (f / 110) ** 2 / (1 + (f / 110) ** 2) / (1 + (f / 650) ** 2) ** 0.75
    wanted /= np.sqrt(1 + (f / 4500) ** 8)
    loop = np.fft.irfft(spectrum * wanted / level**BALANCE, len(loop))
    return loop * LEVEL / loop.std()


def in_step(
    loop: np.ndarray, other: np.ndarray, speed: float, its: float
) -> np.ndarray:
    """Start at the same cylinder as `other`: the turn of the loop that looks most like it."""
    turn = FIRINGS / speed * RATE
    at = np.linspace(0, 4, 2000, endpoint=False)  # cycles

    def shape(sound: np.ndarray, cycle: float) -> np.ndarray:
        return np.interp(at * cycle, np.arange(len(sound)), sound)

    reference = shape(other, FIRINGS / its * RATE)
    turns = [np.roll(loop, -round(k * turn / 32)) for k in range(32)]
    return max(turns, key=lambda t: float(shape(t, turn) @ reference))


if __name__ == "__main__":
    main(*sys.argv[1:])
