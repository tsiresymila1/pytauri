"""The sun, against well known values."""

from datetime import date

import pytest
from scene_viewer.services import sun

PARIS = 48.85


def test_solstices_in_paris() -> None:
    summer, winter = (
        sun.day(PARIS, date(2026, 6, 21)),
        sun.day(PARIS, date(2026, 12, 21)),
    )
    noon = 12 * sun.STEPS
    assert summer.positions[noon].altitude == pytest.approx(90 - PARIS + 23.44, abs=0.1)
    assert winter.positions[noon].altitude == pytest.approx(90 - PARIS - 23.44, abs=0.1)
    assert summer.positions[noon].azimuth == pytest.approx(180)
    assert summer.sunrise == pytest.approx(3.99, abs=0.1)
    assert winter.sunrise == pytest.approx(7.96, abs=0.1)


def test_it_rises_in_the_east() -> None:
    morning = sun.day(PARIS, date(2026, 3, 20)).positions[8 * sun.STEPS]
    assert 90 < morning.azimuth < 180


def test_south_of_the_equator_it_goes_by_the_north() -> None:
    noon = sun.day(-33.9, date(2026, 12, 1)).positions[12 * sun.STEPS]
    assert min(noon.azimuth, 360 - noon.azimuth) == pytest.approx(0, abs=0.1)


def test_polar_day() -> None:
    day = sun.day(78, date(2026, 6, 21))
    assert day.sunrise is None
    assert min(p.altitude for p in day.positions) > 0
