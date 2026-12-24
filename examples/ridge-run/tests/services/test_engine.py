"""The loops of the engine: no seam, no clipping, the right note."""

import numpy as np
import pytest
from ridge_run.services import engine


@pytest.mark.parametrize("pull", [False, True])
@pytest.mark.parametrize("rpm", engine.SPEEDS)
def test_loop(rpm: int, pull: bool) -> None:
    sound = engine.loop(rpm, pull)
    assert np.isfinite(sound).all()
    assert (np.abs(sound) >= 1).mean() < 0.001
    # the jump from the end to the start is like any other
    assert abs(sound[0] - sound[-1]) < np.abs(np.diff(sound)).max() * 1.01
    # it is a six-cylinder: three firings a turn
    spectrum = np.abs(np.fft.rfft(sound))
    hz = np.fft.rfftfreq(len(sound), 1 / engine.RATE)
    firing = rpm / 60 * engine.CYLINDERS / 2
    near = np.abs(hz - firing) < firing * 0.06
    low = (hz > firing * 0.3) & (hz < firing * 0.7)
    assert spectrum[near].max() > 2 * np.median(spectrum[low])


def test_pack_holds_every_loop() -> None:
    data = engine.pack()
    rate, count = np.frombuffer(data, "<u4", 2)
    assert (rate, count) == (engine.RATE, len(engine.SPEEDS))
    at = 8
    for expected in engine.SPEEDS:
        rpm, samples = np.frombuffer(data, "<u4", 2, at)
        assert rpm == expected
        at += 8 + 2 * 2 * samples
    assert at == len(data)
