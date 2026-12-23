"""The chart of accounts: add an account, rename one. Codes are unique, kinds are fixed."""

import re

from sqlmodel import Session, select

from accounting.errors import LedgerError
from accounting.models import KINDS, Account

CODE = re.compile(r"^\d{3,10}$")


def save_account(session: Session, code: str, name: str, kind: str) -> Account:
    """Create the account `code`, or rename it. The kind of an existing account cannot change."""
    code, name = code.strip(), name.strip()
    if not CODE.match(code):
        raise LedgerError("the code is 3 to 10 digits")
    if not name:
        raise LedgerError("an account needs a name")
    if kind not in KINDS:
        raise LedgerError(f"kind must be one of {', '.join(KINDS)}")
    account = session.exec(select(Account).where(Account.code == code)).first()
    if account is None:
        account = Account(code=code, name=name, kind=kind)
    else:
        if account.kind != kind:
            raise LedgerError(
                f"account {code} is {account.kind}: its kind cannot change"
            )
        account.name = name
    session.add(account)
    session.commit()
    session.refresh(account)
    return account
