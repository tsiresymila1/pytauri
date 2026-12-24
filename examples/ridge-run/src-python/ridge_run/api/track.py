"""Tracks: one binary reply, read by the page as typed arrays (no JSON)."""

from pydantic import BaseModel, Field

from ridge_run.registry import commands
from ridge_run.services import track


class TrackIn(BaseModel):
    seed: int = Field(ge=0, le=999_999)


@commands.command()
def track_load(body: TrackIn) -> bytes:
    return track.pack(track.generate(body.seed))
