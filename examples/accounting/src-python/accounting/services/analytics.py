"""Analytical accounting: axes, sections, and the split of journal lines between sections.

Active only when the `analytics` parameter is true. Each line's allocations (per axis) must add
up to the line itself, signed like the line (debit − credit), so nothing is lost or invented.
"""

from sqlmodel import Session, select

from accounting.errors import LedgerError
from accounting.models import AnalyticAllocation, AnalyticAxis, AnalyticSection, Line, Account
from accounting.services import settings as settings_service


def _check_enabled(s: Session) -> None:
    if settings_service.get_settings(s)["analytics"] != "true":
        raise LedgerError("analytical accounting is off: enable it in the parameters")


def create_axis(s: Session, code: str, name: str) -> AnalyticAxis:
    _check_enabled(s)
    code, name = code.strip(), name.strip()
    if not code or not name:
        raise LedgerError("an axis needs a code and a name")
    if s.exec(select(AnalyticAxis).where(AnalyticAxis.code == code)).first():
        raise LedgerError(f"axis {code} already exists")
    axis = AnalyticAxis(code=code, name=name)
    s.add(axis)
    s.commit()
    s.refresh(axis)
    return axis


def create_section(s: Session, axis_code: str, code: str, name: str) -> AnalyticSection:
    _check_enabled(s)
    axis = s.exec(select(AnalyticAxis).where(AnalyticAxis.code == axis_code)).first()
    if axis is None:
        raise LedgerError(f"unknown axis {axis_code}")
    code, name = code.strip(), name.strip()
    if not code or not name:
        raise LedgerError("a section needs a code and a name")
    if s.exec(select(AnalyticSection).where(AnalyticSection.axis_id == axis.id, AnalyticSection.code == code)).first():
        raise LedgerError(f"section {code} already exists on axis {axis_code}")
    section = AnalyticSection(axis_id=axis.id, code=code, name=name)
    s.add(section)
    s.commit()
    s.refresh(section)
    return section


def allocate(s: Session, line_id: int, axis_code: str, parts: list[dict]) -> int:
    """Split one line on one axis: `parts` = [{"section": code, "amount": cents signed}].

    The parts must add up exactly to the line (debit − credit). An existing split on this axis
    is replaced. Returns the number of parts stored.
    """
    _check_enabled(s)
    line = s.get(Line, line_id)
    if line is None:
        raise LedgerError("unknown journal line")
    axis = s.exec(select(AnalyticAxis).where(AnalyticAxis.code == axis_code)).first()
    if axis is None:
        raise LedgerError(f"unknown axis {axis_code}")
    total = line.debit - line.credit
    sections = {x.id: x for x in s.exec(select(AnalyticSection).where(AnalyticSection.axis_id == axis.id))}
    by_code = {x.code: x for x in sections.values()}
    rows = []
    for part in parts:
        section = by_code.get(str(part.get("section", "")))
        if section is None:
            raise LedgerError(f"unknown section {part.get('section')} on axis {axis_code}")
        rows.append((section, int(part.get("amount", 0))))
    if sum(a for _, a in rows) != total:
        raise LedgerError(f"the parts must add up to the line ({total} cents)")
    # replace the existing split of this line on this axis
    for old in s.exec(select(AnalyticAllocation).where(AnalyticAllocation.line_id == line.id)):
        if old.section_id in sections:
            s.delete(old)
    for section, amount in rows:
        s.add(AnalyticAllocation(line_id=line.id, section_id=section.id, amount=amount))
    s.commit()
    return len(rows)


def section_report(s: Session, axis_code: str, year: str | None = None) -> dict:
    """Per section of the axis: the signed sum of its allocations (debit − credit)."""
    _check_enabled(s)
    axis = s.exec(select(AnalyticAxis).where(AnalyticAxis.code == axis_code)).first()
    if axis is None:
        raise LedgerError(f"unknown axis {axis_code}")
    from accounting.services.reports import year_filter  # noqa: PLC0415
    from accounting.models import Entry  # noqa: PLC0415

    q = (
        select(AnalyticSection.code, AnalyticSection.name, AnalyticAllocation.amount, Account.kind)
        .join(AnalyticAllocation, AnalyticAllocation.section_id == AnalyticSection.id)
        .join(Line, Line.id == AnalyticAllocation.line_id)
        .join(Entry, Entry.id == Line.entry_id)
        .join(Account, Account.id == Line.account_id)
        .where(AnalyticSection.axis_id == axis.id)
    )
    f = year_filter(year)
    if f is not None:
        q = q.where(f)
    out: dict[str, dict] = {}
    for code, name, amount, _kind in s.exec(q):
        row = out.setdefault(code, {"code": code, "name": name, "amount": 0})
        row["amount"] += amount
    return {"axis": axis.code, "sections": sorted(out.values(), key=lambda r: r["code"])}


def list_axes(s: Session) -> list[dict]:
    """All axes with their sections (for the screens and the report selectors)."""
    _check_enabled(s)
    out = []
    for axis in s.exec(select(AnalyticAxis).order_by(AnalyticAxis.code)):
        sections = s.exec(
            select(AnalyticSection).where(AnalyticSection.axis_id == axis.id).order_by(AnalyticSection.code)
        )
        out.append({
            "code": axis.code,
            "name": axis.name,
            "sections": [{"code": x.code, "name": x.name} for x in sections],
        })
    return out


def allocations_of(s: Session, line_id: int) -> list[dict]:
    """The analytical parts of one journal line, signed like the line (debit − credit)."""
    rows = s.exec(
        select(AnalyticAllocation, AnalyticSection, AnalyticAxis)
        .join(AnalyticSection, AnalyticSection.id == AnalyticAllocation.section_id)
        .join(AnalyticAxis, AnalyticAxis.id == AnalyticSection.axis_id)
        .where(AnalyticAllocation.line_id == line_id)
        .order_by(AnalyticAxis.code, AnalyticSection.code)
    )
    return [
        {"axis": axis.code, "section": section.code, "amount": part.amount}
        for part, section, axis in rows
    ]
