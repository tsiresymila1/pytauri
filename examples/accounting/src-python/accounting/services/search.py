"""Global search: invoices, purchases, quotes, contacts, entries and accounts matching a text."""

from sqlmodel import Session, col, or_, select

from accounting.models import Account, Contact, Entry, Invoice, PurchaseInvoice, Quote

LIMIT = 5  # results per kind


def _position(s: Session, model, row_id: int, order, *where) -> int:
    """The row's rank in its screen's list, so the screen can open on the right page.

    The order and filter must stay those of the list commands (api/).
    """
    return s.exec(select(model.id).where(*where).order_by(*order)).all().index(row_id)


def _of_year(model, date: str):
    year = date[:4]
    return (model.date >= f"{year}-01-01", model.date < f"{int(year) + 1}-01-01")


def search(s: Session, text: str) -> list[dict]:
    """Up to `LIMIT` matches of each kind, newest first. Under 2 characters: nothing."""
    text = text.strip()
    if len(text) < 2:
        return []

    def has(column):
        return col(column).icontains(text, autoescape=True)

    out: list[dict] = []

    def newest(model):
        return (col(model.date).desc(), col(model.id).desc())

    def add(screen: str, kind: str, title: str, position: int, subtitle: str = "", date: str = "", amount: int | None = None):
        hit = {"screen": screen, "kind": kind, "title": title, "position": position}
        out.append(hit | {"subtitle": subtitle, "date": date, "amount": amount})

    for model, screen, kind in ((Invoice, "invoices", "Facture"), (Quote, "quotes", "Devis")):
        q = (
            select(model, Contact.name)
            .join(Contact, col(Contact.id) == model.contact_id)
            .where(or_(has(model.number), has(Contact.name)))
            .order_by(col(model.date).desc())
            .limit(LIMIT)
        )
        for row, name in s.exec(q):
            credit = getattr(row, "kind", "") == "credit"
            where = () if model is Quote else _of_year(model, row.date)  # the quotes list has all years
            if credit:
                where += (Invoice.kind == "credit",)
            position = _position(s, model, row.id, newest(model), *where)
            add("credits" if credit else screen, "Avoir" if credit else kind, row.number, position, name, row.date, row.total_ttc)
    q = (
        select(PurchaseInvoice, Contact.name)
        .join(Contact, col(Contact.id) == PurchaseInvoice.contact_id)
        .where(or_(has(PurchaseInvoice.number), has(PurchaseInvoice.label), has(Contact.name)))
        .order_by(col(PurchaseInvoice.date).desc())
        .limit(LIMIT)
    )
    for row, name in s.exec(q):
        position = _position(s, PurchaseInvoice, row.id, newest(PurchaseInvoice), *_of_year(PurchaseInvoice, row.date))
        add("purchases", "Achat", row.number or row.label, position, name, row.date, row.total_ttc)
    for c in s.exec(select(Contact).where(or_(has(Contact.name), has(Contact.email))).limit(LIMIT)):
        add("contacts", "Tiers", c.name, _position(s, Contact, c.id, (Contact.name,)), c.email)
    q = select(Entry).where(or_(has(Entry.label), has(Entry.reference))).order_by(col(Entry.date).desc()).limit(LIMIT)
    for e in s.exec(q):
        position = _position(s, Entry, e.id, newest(Entry), *_of_year(Entry, e.date))
        add("journal", "Écriture", e.label, position, e.reference, e.date)
    for a in s.exec(select(Account).where(or_(has(Account.code), has(Account.name))).limit(LIMIT)):
        add("accounts", "Compte", f"{a.code} {a.name}", _position(s, Account, a.id, (Account.code,)))
    return out
