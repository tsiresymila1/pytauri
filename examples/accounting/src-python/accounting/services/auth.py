"""Accounts and roles of the file: passwords (scrypt, stdlib), login with a short lock after failures.

The database is a local file, so this protects the data from casual use and from a
copied file (scrypt makes a password guess expensive). It is not a server login.
"""

import hashlib
import re
import secrets
import time

from sqlmodel import Session, func, select

from accounting.errors import LedgerError
from accounting.models import User

ROLES = {
    "admin": "Administrateur",
    "accountant": "Comptable",
    "reader": "Lecture seule",
}
# what each role may do: "read" (any signed-in user), "write" (accounting), "admin" (users)
PERMISSIONS = {
    "admin": {"read", "write", "admin"},
    "accountant": {"read", "write"},
    "reader": {"read"},
}
USERNAME = re.compile(r"^[a-z0-9._-]{3,32}$")
MAX_FAILURES = 5
LOCK_SECONDS = 60
_failures: dict[str, tuple[int, float]] = {}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt_hex),
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return secrets.compare_digest(digest.hex(), digest_hex)


def has_users(s: Session) -> bool:
    return s.exec(select(func.count()).select_from(User)).one() > 0


def check_fields(username: str, password: str | None, role: str) -> None:
    if not USERNAME.match(username):
        raise LedgerError(
            "username: 3 to 32 letters, digits, dot, dash or underscore (lower case)"
        )
    if password is not None and len(password) < 8:
        raise LedgerError("the password has at least 8 characters")
    if role not in ROLES:
        raise LedgerError(f"role must be one of {', '.join(ROLES)}")


def create_user(
    s: Session, username: str, full_name: str, password: str, role: str
) -> User:
    username = username.strip().lower()
    check_fields(username, password, role)
    if s.exec(select(User).where(User.username == username)).first():
        raise LedgerError(f"the user {username} already exists")
    user = User(
        username=username,
        full_name=full_name.strip(),
        role=role,
        password_hash=hash_password(password),
        active=True,
    )
    s.add(user)
    s.commit()
    s.refresh(user)
    return user


def authenticate(s: Session, username: str, password: str) -> User:
    key = username.strip().lower()
    count, since = _failures.get(key, (0, 0.0))
    if count >= MAX_FAILURES and time.monotonic() - since < LOCK_SECONDS:
        raise LedgerError("too many attempts: wait a minute")
    user = s.exec(select(User).where(User.username == key)).first()
    if (
        user is None
        or not user.active
        or not verify_password(password, user.password_hash)
    ):
        _failures[key] = (count + 1, time.monotonic())
        raise LedgerError("wrong username or password")
    _failures.pop(key, None)
    return user


def update_user(
    s: Session,
    user_id: int,
    *,
    full_name: str | None = None,
    role: str | None = None,
    active: bool | None = None,
    password: str | None = None,
) -> User:
    user = s.get(User, user_id)
    if user is None:
        raise LedgerError("unknown user")
    check_fields(user.username, password, role or user.role)
    if role is not None:
        user.role = role
    if active is not None:
        user.active = active
    if full_name is not None:
        user.full_name = full_name.strip()
    if password:
        user.password_hash = hash_password(password)
    if user.role != "admin" or not user.active:
        remaining = s.exec(
            select(func.count())
            .select_from(User)
            .where(User.role == "admin", User.active == True, User.id != user.id)  # noqa: E712
        ).one()
        if remaining == 0:
            raise LedgerError("the file needs at least one active administrator")
    s.add(user)
    s.commit()
    s.refresh(user)
    return user
