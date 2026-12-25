"""Records: the best lap of each track, with its ghost."""

from pydantic import BaseModel, Field
from pytauri_wheel import InvokeException

from ridge_run.errors import GameError
from ridge_run.registry import commands
from ridge_run.services import records


class SeedIn(BaseModel):
    seed: int = Field(ge=0, le=999_999)
    traffic: bool = False
    difficulty: records.Difficulty = "hard"


class LapIn(SeedIn):
    time_ms: int
    ghost: list[float]


@commands.command()
def record_get(body: SeedIn) -> records.Best | None:
    return records.get(body.seed, body.traffic, body.difficulty)


@commands.command()
def record_save(body: LapIn) -> bool:
    """Keep the lap if it beats the record; tells whether it did."""
    try:
        return records.save(
            body.seed, body.time_ms, body.ghost, body.traffic, body.difficulty
        )
    except GameError as e:
        raise InvokeException(str(e)) from None
