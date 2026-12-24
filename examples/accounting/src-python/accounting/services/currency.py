"""Multi-currency: exchange rates, conversion, and the unrealised exchange difference.

Amounts are cents in their own currency. A rate is "foreign units per 1 base unit", stored in
micro-units (1.08 USD per EUR is 1_080_000). Conversion rounds half away from zero.

Revaluation (`revalue`): for each account carrying foreign-currency lines, the base balance is
compared with the foreign balance at the closing rate. The difference is posted with 476 (loss,
unrealised) or 477 (gain, unrealised). It is not reversed automatically: that is a year-start task.
"""

from sqlmodel import Session, select

from accounting.errors import LedgerError, check_date
from accounting.models import Account, ExchangeRate, Line, Entry
from accounting.services import settings as settings_service
from accounting.services.journal import LineIn, post

MICRO = 1_000_000


def _base(s: Session) -> str:
    return settings_service.get_settings(s)["currency"]


def set_rate(s: Session, currency: str, day: str, rate: float) -> ExchangeRate:
    """Store the rate of `currency` from `day` on (foreign units per 1 base unit)."""
    check_date(day)
    if currency not in settings_service.CURRENCIES:
        raise LedgerError(f"unknown currency {currency}")
    if currency == _base(s):
        raise LedgerError("the base currency has no rate")
    if rate <= 0:
        raise LedgerError("the rate must be positive")
    micro = round(rate * MICRO)
    row = s.exec(
        select(ExchangeRate).where(ExchangeRate.currency == currency, ExchangeRate.day == day)
    ).first()
    if row is None:
        row = ExchangeRate(currency=currency, day=day, rate_micro=micro)
    row.rate_micro = micro
    s.add(row)
    s.commit()
    s.refresh(row)
    return row


def rate_on(s: Session, currency: str, day: str) -> int:
    """The latest rate of `currency` on or before `day` (micro-units). Refuses if none."""
    row = s.exec(
        select(ExchangeRate)
        .where(ExchangeRate.currency == currency, ExchangeRate.day <= day)
        .order_by(ExchangeRate.day.desc())
    ).first()
    if row is None:
        raise LedgerError(f"no {currency} rate on or before {day}")
    return row.rate_micro


def _round_div(num: int, den: int) -> int:
    """Integer division rounded half away from zero."""
    q, r = divmod(abs(num), den)
    if 2 * r >= den:
        q += 1
    return q if num >= 0 else -q


def to_base(foreign: int, rate_micro: int) -> int:
    """Foreign cents → base cents at `rate_micro`."""
    return _round_div(foreign * MICRO, rate_micro)


def revalue(s: Session, day: str, currency: str) -> int | None:
    """Post the unrealised exchange difference of `currency` at `day`. Returns the entry id or None."""
    check_date(day)
    if currency == _base(s):
        raise LedgerError("the base currency is not revalued")
    rate = rate_on(s, currency, day)
    rows = s.exec(
        select(Account.code, Account.kind, Line.debit, Line.credit, Line.fx_amount)
        .join(Line, Line.account_id == Account.id)
        .join(Entry, Entry.id == Line.entry_id)
        .where(Line.currency == currency, Entry.date <= day)
    ).all()
    book: dict[str, int] = {}
    fx_balance: dict[str, int] = {}
    for code, _kind, debit, credit, fx in rows:
        book[code] = book.get(code, 0) + debit - credit
        fx_balance[code] = fx_balance.get(code, 0) + (fx if debit else -fx)
    lines: list[LineIn] = []
    loss = gain = 0  # unrealised: losses go to 476, gains to 477
    for code in sorted(book):
        target = to_base(fx_balance[code], rate)
        adj = target - book[code]  # debit − credit
        if adj == 0:
            continue
        if adj > 0:
            lines.append(LineIn(code, debit=adj, currency=currency))
            gain += adj
        else:
            lines.append(LineIn(code, credit=-adj, currency=currency))
            loss += -adj
    if not lines:
        return None
    if loss:
        lines.append(LineIn("476", debit=loss))
    if gain:
        lines.append(LineIn("477", credit=gain))
    entry = post(s, day, f"Écart de conversion {currency} au {day}", lines, kind="normal")
    return entry.id


def list_rates(s: Session) -> list[dict]:
    """Every stored rate, newest first."""
    rows = s.exec(select(ExchangeRate).order_by(ExchangeRate.day.desc(), ExchangeRate.currency))
    return [{"currency": r.currency, "day": r.day, "rate": r.rate_micro / MICRO} for r in rows]
