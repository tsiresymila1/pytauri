"""The search field of the app bar."""

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command
from accounting.services import search as service


class SearchIn(BaseModel):
    text: str


@command(perm="read")
def search(body: SearchIn) -> list[dict]:
    with db.session() as s:
        return service.search(s, body.text)
