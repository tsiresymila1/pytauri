"""Pay slips: the salary entry, then the settlement with the bank (net pay, contributions, withholding)."""

from sqlmodel import Session, select

from accounting.errors import LedgerError, check_date
from accounting.models import Employee, Payslip
from accounting.services.journal import LineIn, post


def rounded(amount: float) -> int:
    return round(amount)


def create_payslip(s: Session, employee_id: int, period: str, date: str, gross: int) -> Payslip:
    """Book the salary: 641 + 645 debit; net pay, contributions and withholding credit."""
    check_date(date)
    if len(period) != 7 or period[4] != "-" or not period[:4].isdigit() or not period[5:].isdigit():
        raise LedgerError("the period is YYYY-MM")
    if gross <= 0:
        raise LedgerError("the gross pay must be positive")
    emp = s.get(Employee, employee_id)
    if emp is None:
        raise LedgerError("choose an employee")
    ce = rounded(gross * emp.employee_rate / 100)
    cr = rounded(gross * emp.employer_rate / 100)
    wh = rounded(gross * emp.withholding_rate / 100)
    net = gross - ce - wh
    if net < 0:
        raise LedgerError("the deductions are larger than the gross pay")
    entry = post(
        s,
        date,
        f"Paie {period} - {emp.name}",
        [
            LineIn("641", debit=gross),
            *([LineIn("645", debit=cr)] if cr else []),
            LineIn("421", credit=net),
            *([LineIn("431", credit=ce + cr)] if ce + cr else []),
            *([LineIn("4421", credit=wh)] if wh else []),
        ],
        reference=period,
        journal="OD",
    )
    slip = Payslip(
        employee_id=employee_id, period=period, date=date, gross=gross,
        employee_charges=ce, employer_charges=cr, withholding=wh, net=net, entry_id=entry.id,
    )
    s.add(slip)
    s.commit()
    return slip


def pay_payslip(s: Session, slip_id: int, date: str, bank_code: str = "512") -> Payslip:
    """Pay the net to the employee, and settle the contributions and withholding, from the bank."""
    check_date(date)
    slip = s.get(Payslip, slip_id)
    if slip is None:
        raise LedgerError("unknown pay slip")
    if slip.paid:
        raise LedgerError("this pay slip is already paid")
    emp = s.get(Employee, slip.employee_id)
    charges = slip.employee_charges + slip.employer_charges
    entry = post(
        s,
        date,
        f"Paiement {slip.period} - {emp.name if emp else ''}",
        [
            LineIn("421", debit=slip.net),
            *([LineIn("431", debit=charges)] if charges else []),
            *([LineIn("4421", debit=slip.withholding)] if slip.withholding else []),
            LineIn(bank_code, credit=slip.net + charges + slip.withholding),
        ],
        reference=slip.period,
        journal="BQ",
    )
    slip.paid = True
    slip.payment_entry_id = entry.id
    s.add(slip)
    s.commit()
    return slip


def employees(s: Session) -> list[Employee]:
    return list(s.exec(select(Employee).order_by(Employee.name)))
