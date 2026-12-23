"""The FEC: the French file of accounting entries, controlled by the tax administration.

Eighteen columns, tab-separated, dates YYYYMMDD, amounts with a decimal comma. Every
entry of the year, closing and opening included, with the auxiliary account of
customers and suppliers when the entry is about an invoice.
"""

from sqlmodel import Session, select

from accounting.models import Account, Contact, Entry, Invoice, Line

COLUMNS = (
    "JournalCode",
    "JournalLib",
    "EcritureNum",
    "EcritureDate",
    "CompteNum",
    "CompteLib",
    "CompAuxNum",
    "CompAuxLib",
    "PieceRef",
    "PieceDate",
    "EcritureLib",
    "Debit",
    "Credit",
    "EcritureLet",
    "DateLet",
    "ValidDate",
    "Montantdevise",
    "Idevise",
)
JOURNAL_LABELS = {
    "VT": "Ventes",
    "AC": "Achats",
    "BQ": "Banque",
    "OD": "Opérations diverses",
}


def _amount(cents: int) -> str:
    return f"{cents / 100:.2f}".replace(".", ",")


def build_fec(session: Session, year: str) -> str:
    """The FEC text of the year (entries dated in `year`)."""
    accounts = {a.id: a for a in session.exec(select(Account))}
    contacts = {c.id: c for c in session.exec(select(Contact))}
    # invoice and payment entries carry the customer: its auxiliary account on the 411 line
    customer_of: dict[int, int] = {}
    for inv in session.exec(select(Invoice)):
        for entry_id in (inv.entry_id, inv.payment_entry_id):
            if entry_id is not None:
                customer_of[entry_id] = inv.contact_id
    rows = [
        "\t".join(COLUMNS),
    ]
    entries = session.exec(
        select(Entry)
        .where(Entry.date >= f"{year}-01-01", Entry.date <= f"{year}-12-31")
        .order_by(Entry.date, Entry.id)
    ).all()
    for entry in entries:
        date = entry.date.replace("-", "")
        for line in session.exec(
            select(Line).where(Line.entry_id == entry.id).order_by(Line.id)
        ):
            account = accounts[line.account_id]
            aux_id = customer_of.get(entry.id) if account.code == "411" else None
            aux = contacts.get(aux_id) if aux_id else None
            rows.append(
                "\t".join(
                    [
                        entry.journal,
                        JOURNAL_LABELS.get(entry.journal, entry.journal),
                        str(entry.id),
                        date,
                        account.code,
                        account.name,
                        str(aux.id) if aux else "",
                        aux.name if aux else "",
                        entry.reference,
                        date,
                        entry.label,
                        _amount(line.debit),
                        _amount(line.credit),
                        "",
                        "",
                        date,
                        "",
                        "",
                    ]
                )
            )
    return "\r\n".join(rows) + "\r\n"
