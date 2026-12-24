"""Payroll: employees (with their contribution rates), pay slips, settlement."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from pathlib import Path

from accounting.models import Company, Employee, Payslip
from accounting.services import payroll as service
from accounting.services import pdf


class YearOpt(BaseModel):
    year: Optional[str] = None


class EmployeeIn(BaseModel):
    id: Optional[int] = None
    name: str
    role: str = ""
    employee_rate: float = 0.0
    employer_rate: float = 0.0
    withholding_rate: float = 0.0


class SlipIn(BaseModel):
    employee_id: int
    period: str
    date: str
    gross: int


class SlipRef(BaseModel):
    id: int
    date: str


@command(perm="read")
def employees() -> list[dict[str, Any]]:
    with db.session() as s:
        return [e.model_dump() for e in service.employees(s)]


@command(perm="write")
def employee_save(body: EmployeeIn) -> dict[str, Any]:
    if not body.name.strip():
        raise fail(LedgerError("an employee needs a name"))
    for rate in (body.employee_rate, body.employer_rate, body.withholding_rate):
        if not 0 <= rate <= 100:
            raise fail(LedgerError("rates are percentages between 0 and 100"))
    with db.write_lock, db.session() as s:
        e = s.get(Employee, body.id) if body.id else None
        if e is None:
            e = Employee()
        e.name = body.name.strip()
        e.role = body.role.strip()
        e.employee_rate = body.employee_rate
        e.employer_rate = body.employer_rate
        e.withholding_rate = body.withholding_rate
        s.add(e)
        s.commit()
        s.refresh(e)
        return e.model_dump()


@command(perm="read")
def payslips(body: YearOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        q = select(Payslip).order_by(Payslip.period.desc(), Payslip.id.desc())
        if body.year:
            q = q.where(Payslip.period.startswith(f"{body.year}-"))
        names = {e.id: e.name for e in s.exec(select(Employee))}
        return [{**p.model_dump(), "employee": names.get(p.employee_id, "?")} for p in s.exec(q)]


@command(perm="write")
def payslip_create(body: SlipIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            p = service.create_payslip(s, body.employee_id, body.period, body.date, body.gross)
            return {"id": p.id}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def payslip_pay(body: SlipRef) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            p = service.pay_payslip(s, body.id, body.date)
            return {"id": p.id}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def payslip_pdf(body: SlipRef) -> str:
    """Write the pay slip as a PDF in ~/Documents/Accounting/paie and return its path."""
    with db.session() as s:
        slip = s.get(Payslip, body.id)
        if slip is None:
            raise fail(LedgerError("unknown pay slip"))
        employee = s.get(Employee, slip.employee_id)
        if employee is None:
            raise fail(LedgerError("unknown employee"))
        company = s.get(Company, 1) or Company(id=1)
        data = pdf.payslip_pdf(slip, employee, company)
        out_dir = Path.home() / "Documents" / "Accounting" / "paie"
        out_dir.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() else "_" for c in employee.name)
        path = out_dir / f"bulletin-{slip.period}-{safe}.pdf"
        path.write_bytes(data)
        return str(path)
