"""French VAT return (CA3, régime réel normal): the calculation rules of the official notice.

Rules taken from the notice 3310-CA3-SD (2026): TD = TVA brute (16) − TVA déductible (23) if ≥ 0;
28 = TD − accise imputée (X5); crédit = 25 = 23 − 16 when negative; 27 = 25 − 26 carried to line 22
of the next return; 32 = 28 + 29 (taxes assimilées).

`UNCONFIRMED` lists the boxes whose number or content is not yet checked against the official
form face (the notice gives the meaning, not the box layout for every rate). Do not file with
them until an accountant has checked the form.
"""

from dataclasses import dataclass, field

from sqlmodel import Session, select

from accounting.errors import check_date
from accounting.models import Account, Entry, Invoice, InvoiceLine, Line

# boxes not confirmed on the form face: (box, reason)
UNCONFIRMED = {
    "08/09": "taux normal 20 % : base et TVA, à confirmer sur la page 1 du formulaire",
    "10/11": "DOM : pas géré, valeur 0",
    "T6": "taux 2,1 % : ligne à confirmer",
    "19/20/21/22/23/24": "détail des totaux de TVA déductible : addition supposée, à confirmer",
}


@dataclass
class Ca3:
    start: str
    end: str
    lines: dict[str, int] = field(default_factory=dict)
    unconfirmed: list[str] = field(default_factory=list)

    def get(self, box: str) -> int:
        return self.lines.get(box, 0)


def _sales_by_rate(s: Session, start: str, end: str) -> dict[int, tuple[int, int]]:
    """{rate: (base HT, TVA)} of the invoices dated in the period."""
    rows = s.exec(
        select(InvoiceLine.vat_rate, InvoiceLine.quantity, InvoiceLine.unit_price)
        .join(Invoice, Invoice.id == InvoiceLine.invoice_id)
        .where(Invoice.date >= start, Invoice.date <= end)
    ).all()
    out: dict[int, tuple[int, int]] = {}
    for rate, qty, price in rows:
        base, vat = out.get(rate, (0, 0))
        base += qty * price
        out[rate] = (base, round(base * rate / 100))
    return out


def _vat_movements(s: Session, start: str, end: str) -> dict[str, tuple[int, int]]:
    """{account code: (debit, credit)} of the normal entries in the period, VAT accounts only."""
    codes = ["44562", "44566", "44571"]
    q = (
        select(Account.code, Line.debit, Line.credit)
        .join(Line, Line.account_id == Account.id)
        .join(Entry, Entry.id == Line.entry_id)
        .where(
            Account.code.in_(codes),
            Entry.kind == "normal",
            Entry.date >= start,
            Entry.date <= end,
        )
    )
    out = {c: [0, 0] for c in codes}
    for code, d, c in s.exec(q):
        out[code][0] += d
        out[code][1] += c
    return {c: (v[0], v[1]) for c, v in out.items()}


def ca3(s: Session, start: str, end: str, *, refund_requested: int = 0, carried_credit: int = 0, excise_credit: int = 0, taxes_assimilees: int = 0) -> Ca3:
    """The CA3 of the period. Amounts in cents.

    `carried_credit` is line 22 (the credit of the previous return), `refund_requested` is line 26,
    `excise_credit` is X5 (accise imputée), `taxes_assimilees` is line 29.
    """
    check_date(start)
    check_date(end)
    r = Ca3(start=start, end=end)
    sales = _sales_by_rate(s, start, end)
    vat_brute = 0
    for rate, (base, vat) in sorted(sales.items(), reverse=True):
        if rate == 20:
            r.lines["08"] = base
            r.lines["09"] = vat
        else:
            # other rates (10 %, 5,5 %, 2,1 %) need their box: not mapped yet, flagged below
            r.lines[f"taux_{rate}"] = base
            r.unconfirmed.append(f"taux {rate} % : case non mappée")
        vat_brute += vat
    r.lines["A1"] = sum(b for b, _ in sales.values())
    r.lines["16"] = vat_brute

    mv = _vat_movements(s, start, end)
    r.lines["19"] = mv["44562"][0] - mv["44562"][1]  # immobilisations
    r.lines["20"] = mv["44566"][0] - mv["44566"][1]  # biens et services
    r.lines["21"] = 0  # régularisations: saisie manuelle, à venir
    r.lines["22"] = carried_credit
    r.lines["23"] = r.get("19") + r.get("20") + r.get("21") + r.get("22")

    due = r.get("16") - r.get("23")
    r.lines["TD"] = max(due, 0)
    r.lines["25"] = max(-due, 0)  # crédit de TVA
    r.lines["26"] = refund_requested
    r.lines["27"] = r.get("25") - r.get("26")
    r.lines["X5"] = min(excise_credit, r.get("TD"))  # accise imputée, limitée à TD
    r.lines["28"] = r.get("TD") - r.get("X5")
    r.lines["29"] = taxes_assimilees
    r.lines["32"] = r.get("28") + r.get("29")

    r.unconfirmed = [f"{box} : {why}" for box, why in UNCONFIRMED.items()] + r.unconfirmed
    return r
