"""Payment reminders (relances): overdue invoices per customer, the reminder level, and the letter."""

from datetime import date as _date

from sqlmodel import Session, col, select

from accounting.services.invoices import remaining_ttc

from accounting.models import Company, Contact, Invoice

LEVELS = (
    (30, "Relance amiable"),
    (60, "Deuxième relance"),
    (10_000, "Mise en demeure"),
)


def level_for(days_late: int) -> str:
    for limit, label in LEVELS:
        if days_late <= limit:
            return label
    return LEVELS[-1][1]


def overdue(s: Session, as_of: str) -> list[dict]:
    """Open invoices past due, grouped per customer, with the level of the next reminder."""
    today = _date.fromisoformat(as_of)
    names = {c.id: c.name for c in s.exec(select(Contact))}
    groups: dict[int, dict] = {}
    for inv in s.exec(
        select(Invoice).where(
            col(Invoice.paid).is_(False),
            col(Invoice.credited).is_(False),
            Invoice.kind == "invoice",
            Invoice.due < as_of,
        )
    ):
        late = (today - _date.fromisoformat(inv.due)).days
        group = groups.setdefault(
            inv.contact_id,
            {
                "contact_id": inv.contact_id,
                "contact": names.get(inv.contact_id, "?"),
                "invoices": [],
                "total": 0,
            },
        )
        group["invoices"].append(
            {
                "number": inv.number,
                "due": inv.due,
                "amount": remaining_ttc(s, inv),
                "days_late": late,
                "level": level_for(late),
            }
        )
        group["total"] += inv.total_ttc
    for group in groups.values():
        worst = max(i["days_late"] for i in group["invoices"])
        group["level"] = level_for(worst)
    return sorted(groups.values(), key=lambda g: -g["total"])


def reminder_pdf(s: Session, contact_id: int, as_of: str) -> bytes:
    """A reminder letter listing the overdue invoices of one customer."""
    from fpdf import FPDF  # noqa: PLC0415

    from accounting.services.pdf import _eur, _txt  # noqa: PLC0415

    group = next((g for g in overdue(s, as_of) if g["contact_id"] == contact_id), None)
    if group is None:
        raise ValueError("no overdue invoice for this customer")
    company = s.get(Company, 1) or Company(id=1)
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 18, 18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(
        0, 8, _txt(company.name or "Mon entreprise"), new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 5, _txt(f"Fait le {as_of}"), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.cell(0, 5, _txt(group["contact"]), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(
        0,
        7,
        _txt(f"{group['level']}: factures échues non réglées"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        5.5,
        _txt(
            "Sauf erreur de notre part, les factures suivantes restent impayées à ce jour. "
            "Nous vous remercions de bien vouloir régler le montant dû sans délai."
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 9)
    for w, h in (
        (40, "Facture"),
        (30, "Échéance"),
        (30, "Retard (jours)"),
        (40, "Montant TTC"),
    ):
        pdf.cell(w, 7, h, border="B", align="L" if h == "Facture" else "R")
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for inv in group["invoices"]:
        pdf.cell(40, 6.5, inv["number"], border="B")
        pdf.cell(30, 6.5, inv["due"], border="B", align="R")
        pdf.cell(30, 6.5, str(inv["days_late"]), border="B", align="R")
        pdf.cell(
            40,
            6.5,
            _eur(inv["amount"]),
            border="B",
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(100, 8, "Total à régler")
    pdf.cell(40, 8, _eur(group["total"]), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 8)
    pdf.multi_cell(0, 4.5, _txt(company.legal_mention), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
