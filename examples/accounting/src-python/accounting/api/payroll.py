"""Payroll: employees (with their contribution rates), pay slips, settlement."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import Employee, Payslip
from accounting.services import payroll as service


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
