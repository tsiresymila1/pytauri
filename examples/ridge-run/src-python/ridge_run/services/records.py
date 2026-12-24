"""Best lap per track, and the ghost that replays it."""

import json

from pydantic import BaseModel

from ridge_run import db
from ridge_run.errors import GameError

MAX_LAP_MS = 10 * 60 * 1000
GHOST_HZ = 10
"""Ghost samples per second, four numbers each: x, y, z, yaw."""


class Best(BaseModel):
    time_ms: int
    ghost: list[float]


def get(seed: int) -> Best | None:
    with db.connect() as c:
        row = c.execute(
            "SELECT time_ms, ghost FROM best WHERE seed = ?", (seed,)
        ).fetchone()
    c.close()
    return Best(time_ms=row[0], ghost=json.loads(row[1])) if row else None


def save(seed: int, time_ms: int, ghost: list[float]) -> bool:
    if not 0 < time_ms <= MAX_LAP_MS:
        raise GameError("this lap time is not possible")
    if len(ghost) % 4 or len(ghost) > 4 * (MAX_LAP_MS / 1000 * GHOST_HZ + 2):
        raise GameError("this ghost is not valid")
    with db.connect() as c:
        changed = c.execute(
            "INSERT INTO best VALUES (?, ?, ?) ON CONFLICT (seed) DO UPDATE"
            " SET time_ms = excluded.time_ms, ghost = excluded.ghost"
            " WHERE excluded.time_ms < best.time_ms",
            (seed, time_ms, json.dumps(ghost)),
        ).rowcount
    c.close()
    return changed > 0
