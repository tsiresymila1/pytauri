"""Multi-currency: exchange rates, conversion, the year-end revaluation and its reversal.

Convention (the same as the invoices'): a rate is "base units per 1 unit of the foreign currency",
stored in micro-units. With EUR as base, 1 USD = 0.92 EUR is 920_000; with MGA as base,
1 USD = 4 500 MGA is 4_500_000_000. Any base currency works. Conversion rounds half away from zero.

Revaluation (`revalue`): for each account carrying foreign-currency lines, the base balance is
compared with the foreign balance at the closing rate. The difference is posted with 476 (loss,
unrealised) or 477 (gain, unrealised). `reverse_revaluations` undoes them at the start of the next year.
"""

from sqlmodel import Session, select

from accounting.errors import LedgerError, check_date
from accounting.models import Account, Entry, ExchangeRate, Line, Setting
from accounting.services import settings as settings_service
from accounting.services.journal import LineIn, post

MICRO = 1_000_000
CONVENTION_KEY = "fx_rates_convention"
CONVENTION = "book_per_foreign"  # base units per 1 foreign unit
REVAL_LABEL = "Écart de conversion"


def base_currency(s: Session) -> str:
    """The company's book currency (parameter `currency`)."""
    return settings_service.get_settings(s)["currency"]


def migrate_convention(s: Session) -> int:
    """Rates stored before the change were "foreign units per base unit": invert them once.

    Returns the number of rows converted. Safe to call again (it is recorded in the settings).
    """
    flag = s.get(Setting, CONVENTION_KEY)
    if flag is not None and flag.value == CONVENTION:
        return 0
    rows = list(s.exec(select(ExchangeRate)))
    for row in rows:
        if row.rate_micro > 0:
            # v = foreign per base (micro) → base per foreign (micro) = 1e12 / v
            row.rate_micro = _round_div(MICRO * MICRO, row.rate_micro)
            s.add(row)
    s.add(Setting(key=CONVENTION_KEY, value=CONVENTION) if flag is None else flag)
    if flag is not None:
        flag.value = CONVENTION
        s.add(flag)
    s.commit()
    return len(rows)


def set_rate(s: Session, currency: str, day: str, rate: float) -> ExchangeRate:
    """Store the rate of `currency` from `day` on: base units per 1 unit of `currency`."""
    check_date(day)
    if currency not in settings_service.CURRENCIES:
        raise LedgerError(f"unknown currency {currency}")
    if currency == base_currency(s):
        raise LedgerError("the base currency has no rate")
    if rate <= 0:
        raise LedgerError("the rate must be positive")
    micro = round(rate * MICRO)
    if micro <= 0:
        raise LedgerError("the rate is too small to store (6 decimals at most)")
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


def book_per_unit(s: Session, currency: str, day: str) -> float | None:
    """The rate of `currency` at `day` as base units per unit (float), or None when there is none."""
    row = s.exec(
        select(ExchangeRate)
        .where(ExchangeRate.currency == currency, ExchangeRate.day <= day)
        .order_by(ExchangeRate.day.desc())
    ).first()
    return None if row is None else row.rate_micro / MICRO


def _round_div(num: int, den: int) -> int:
    """Integer division rounded half away from zero."""
    q, r = divmod(abs(num), den)
    if 2 * r >= den:
        q += 1
    return q if num >= 0 else -q


def to_base(foreign: int, rate_micro: int) -> int:
    """Foreign cents → base cents at `rate_micro` (base per foreign unit)."""
    return _round_div(foreign * rate_micro, MICRO)


def revalue(s: Session, day: str, currency: str) -> int | None:
    """Post the unrealised exchange difference of `currency` at `day`. Returns the entry id or None."""
    check_date(day)
    if currency == base_currency(s):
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
    entry = post(s, day, f"{REVAL_LABEL} {currency} au {day}", lines, kind="normal")
    return entry.id


def reverse_revaluations(s: Session, year: str) -> int:
    """At the start of `year`, reverse the revaluation entries of the year before.

    The unrealised 476/477 (and the foreign balances' adjustment) go back to the historical cost;
    the next year-end revaluation then measures from there. Returns the number of entries reversed.
    """
    check_date(f"{year}-01-01")
    prev = str(int(year) - 1)
    entries = s.exec(
        select(Entry).where(
            Entry.label.startswith(REVAL_LABEL),
            Entry.date >= f"{prev}-01-01",
            Entry.date < f"{year}-01-01",
        ).order_by(Entry.id)
    ).all()
    count = 0
    for entry in entries:
        lines = s.exec(
            select(Line, Account).join(Account, Account.id == Line.account_id).where(Line.entry_id == entry.id)
        ).all()
        reversed_lines = [
            LineIn(account.code, debit=line.credit, credit=line.debit, currency=line.currency)
            for line, account in lines
        ]
        post(s, f"{year}-01-01", f"Reprise {entry.label.lower()} {prev}", reversed_lines)
        count += 1
    return count


def list_rates(s: Session) -> list[dict]:
    """Every stored rate, newest first (base units per unit)."""
    rows = s.exec(select(ExchangeRate).order_by(ExchangeRate.day.desc(), ExchangeRate.currency))
    return [{"currency": r.currency, "day": r.day, "rate": r.rate_micro / MICRO} for r in rows]
