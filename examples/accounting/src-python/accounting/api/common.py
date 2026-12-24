"""The command registry, and how a failure reaches the UI."""

import functools
import inspect
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from pytauri_wheel import Commands, InvokeException
from sqlmodel import Session, func, select

# the package directory holds app.toml and the capabilities (pytauri reads them from here)
commands = Commands(Path(__file__).resolve().parent.parent)


def fail(e: Exception) -> InvokeException:
    return InvokeException(str(e))


class PageOpt(BaseModel):
    """One page of a list: `page` starts at 0, `size` rows at most (200 max)."""

    page: int = 0
    size: int = 25


def paginate(s: Session, query: Any, page: int, size: int) -> tuple[list[Any], int]:
    """The rows of one page of `query`, and the total number of rows."""
    size = max(1, min(size, 200))
    total = int(s.exec(select(func.count()).select_from(query.subquery())).one())
    rows = list(s.exec(query.offset(max(0, page) * size).limit(size)))
    return rows, total


class Session:
    """The signed-in user of this window. One process, one window: a desktop app, not a server."""

    user_id: int | None = None


session = Session()


def command(perm: str = "read") -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """A pytauri command that checks the caller's role first.

    perm "public": anyone (sign-in, state); "read": any signed-in user; "write": accountant
    and administrator; "admin": administrator only. Checked before the body runs.
    """
    from accounting import db  # noqa: PLC0415
    from accounting.models import User  # noqa: PLC0415
    from accounting.services.auth import PERMISSIONS  # noqa: PLC0415

    def role_allows() -> None:
        if perm == "public":
            return
        if session.user_id is None:
            raise InvokeException("sign in first")
        with db.session() as s:
            user = s.get(User, session.user_id)
            if user is None or not user.active:
                session.user_id = None
                raise InvokeException("sign in first")
            if perm not in PERMISSIONS[user.role]:
                raise InvokeException("your role does not allow this action")

    def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def guarded_async(*args: Any, **kwargs: Any) -> Any:
                role_allows()
                return await fn(*args, **kwargs)

            return commands.command()(guarded_async)

        @functools.wraps(fn)
        def guarded(*args: Any, **kwargs: Any) -> Any:
            role_allows()
            return fn(*args, **kwargs)

        return commands.command()(guarded)

    return decorate
