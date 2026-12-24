"""Where the sun is, for a place and a day."""

import math
from datetime import date

from pydantic import BaseModel

STEPS = 4  # positions in an hour


class SunPosition(BaseModel):
    hour: float  # solar time: at 12 the sun is at its highest
    azimuth: float  # degrees from the north, clockwise
    altitude: float  # degrees above the horizon; negative at night


class SunDay(BaseModel):
    positions: list[SunPosition]
    sunrise: float | None  # hours; None: it does not rise, or does not set
    sunset: float | None


def day(latitude: float, when: date) -> SunDay:
    declination = _declination(when)
    hours = [i / STEPS for i in range(24 * STEPS + 1)]
    half = _half_day(math.radians(latitude), declination)
    return SunDay(
        positions=[
            _position(math.radians(latitude), declination, hour) for hour in hours
        ],
        sunrise=12 - half if half else None,
        sunset=12 + half if half else None,
    )


def _declination(when: date) -> float:
    """Angle of the sun over the equator, in radians (Spencer, 1971; good to 0.04 degree)."""
    t = 2 * math.pi * (when.timetuple().tm_yday - 1) / 365
    return (
        0.006918
        - 0.399912 * math.cos(t) + 0.070257 * math.sin(t)
        - 0.006758 * math.cos(2 * t) + 0.000907 * math.sin(2 * t)
        - 0.002697 * math.cos(3 * t) + 0.00148 * math.sin(3 * t)
    )  # fmt: skip


def _position(latitude: float, declination: float, hour: float) -> SunPosition:
    turn = math.radians((hour - 12) * 15)
    up = math.sin(latitude) * math.sin(declination) + math.cos(latitude) * math.cos(
        declination
    ) * math.cos(turn)
    east = -math.cos(declination) * math.sin(turn)
    north = math.cos(latitude) * math.sin(declination) - math.sin(latitude) * math.cos(
        declination
    ) * math.cos(turn)
    return SunPosition(
        hour=hour,
        azimuth=math.degrees(math.atan2(east, north)) % 360,
        altitude=math.degrees(math.asin(max(-1.0, min(1.0, up)))),
    )


def _half_day(latitude: float, declination: float) -> float | None:
    """Hours between noon and the sunset."""
    c = -math.tan(latitude) * math.tan(declination)
    return math.degrees(math.acos(c)) / 15 if -1 < c < 1 else None
