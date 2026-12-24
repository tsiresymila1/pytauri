"""Budget: an amount per revenue or expense account and month, compared with the actual.

Active only when the `budget` parameter is true (see `services/settings.py`).
"""

from sqlmodel import Session, select

from accounting.errors import LedgerError
from accounting.models import Account, BudgetLine
from accounting.services import settings as settings_service
from accounting.services.reports import balance, totals_by_account

P_L_KINDS = ("revenue", "expense")


def _check_enabled(s: Session) -> None:
    if settings_service.get_settings(s)["budget"] != "true":
        raise LedgerError("the budget module is off: enable it in the parameters")


def save_budget(s: Session, year: int, lines: list[dict]) -> int:
    """Store budget lines `{"code", "month", "amount"}` for `year`. Returns the number stored."""
    _check_enabled(s)
    if not (1900 <= year <= 2999):
        raise LedgerError("year out of range")
    count = 0
    for line in lines:
        code = str(line.get("code", "")).strip()
        account = s.exec(select(Account).where(Account.code == code)).first()
        if account is None:
            raise LedgerError(f"unknown account {code}")
        if account.kind not in P_L_KINDS:
            raise LedgerError(f"account {code} is not a revenue or expense account")
        month = int(line.get("month", 0))
        if not 1 <= month <= 12:
            raise LedgerError("month must be 1 to 12")
        amount = int(line.get("amount", 0))
        row = s.exec(
            select(BudgetLine).where(
                BudgetLine.year == year,
                BudgetLine.account_id == account.id,
                BudgetLine.month == month,
            )
        ).first()
        if row is None:
            row = BudgetLine(year=year, account_id=account.id, month=month)
        row.amount = amount
        s.add(row)
        count += 1
    s.commit()
    return count


def budget_vs_actual(s: Session, year: int) -> dict:
    """Per account: budget for the year, actual for the year, and the gap (actual − budget)."""
    _check_enabled(s)
    budget_by_account: dict[int, int] = {}
    for row in s.exec(select(BudgetLine).where(BudgetLine.year == year)):
        budget_by_account[row.account_id] = budget_by_account.get(row.account_id, 0) + row.amount
    data = totals_by_account(s, str(year), closing=False)
    rows = []
    for code, (account, t) in data.items():
        if account.kind not in P_L_KINDS:
            continue
        budget = budget_by_account.get(account.id, 0)
        actual = balance(account, t)
        if not budget and not actual:
            continue
        rows.append(
            {
                "code": code,
                "name": account.name,
                "kind": account.kind,
                "budget": budget,
                "actual": actual,
                "gap": actual - budget,
            }
        )
    return {"year": year, "rows": rows}


def budget_grid(s: Session, year: int) -> dict[str, list[int]]:
    """{account code: 12 monthly amounts (cents)} for the budget screen."""
    _check_enabled(s)
    grid: dict[str, list[int]] = {}
    for row in s.exec(select(BudgetLine, Account).join(Account, Account.id == BudgetLine.account_id).where(BudgetLine.year == year)):
        line, account = row
        grid.setdefault(account.code, [0] * 12)[line.month - 1] = line.amount
    return grid
