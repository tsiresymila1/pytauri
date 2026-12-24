"""Sign in, sign out, the first administrator, and the users (admin only)."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail, session
from accounting.errors import LedgerError
from accounting.models import User
from accounting.services import auth as service


class LoginIn(BaseModel):
    username: str
    password: str


class SetupIn(BaseModel):
    username: str
    full_name: str = ""
    password: str


class UserIn(BaseModel):
    id: Optional[int] = None
    username: str = ""
    full_name: str = ""
    role: str = "reader"
    active: bool = True
    password: str = ""


def _public(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "role_label": service.ROLES[user.role],
        "active": user.active,
        "photo": user.photo,
    }


@command(perm="public")
def auth_state() -> dict[str, Any]:
    """Whether the file has users yet, and who is signed in."""
    with db.session() as s:
        user = session.user_id and s.get(User, session.user_id)
        return {
            "has_users": service.has_users(s),
            "user": _public(user) if user and user.active else None,
        }


@command(perm="public")
def auth_setup(body: SetupIn) -> dict[str, Any]:
    """The first account of an empty file: it is the administrator, and is signed in."""
    try:
        with db.write_lock, db.session() as s:
            if service.has_users(s):
                raise LedgerError("the file already has users")
            user = service.create_user(
                s, body.username, body.full_name, body.password, "admin"
            )
            session.user_id = user.id
            return _public(user)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="public")
def auth_login(body: LoginIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            user = service.authenticate(s, body.username, body.password)
            session.user_id = user.id
            return _public(user)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="public")
def auth_logout() -> None:
    session.user_id = None


@command(perm="admin")
def users() -> list[dict[str, Any]]:
    with db.session() as s:
        return [_public(u) for u in s.exec(select(User).order_by(User.username))]


@command(perm="admin")
def user_save(body: UserIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            if body.id is None:
                user = service.create_user(
                    s, body.username, body.full_name, body.password, body.role
                )
            else:
                user = service.update_user(
                    s,
                    body.id,
                    full_name=body.full_name,
                    role=body.role,
                    active=body.active,
                    password=body.password or None,
                )
            return _public(user)
    except LedgerError as e:
        raise fail(e) from e
