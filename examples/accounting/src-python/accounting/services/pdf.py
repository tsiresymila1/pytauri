"""The invoice as a PDF, with the seller's legal mentions (core fonts: Latin-1 only)."""

from fpdf import FPDF
from sqlmodel import Session, select

from accounting.errors import LedgerError
from accounting.models import Company, Contact, Employee, Invoice, InvoiceLine, Payslip
from accounting.services.invoices import InvoiceLineIn, invoice_totals


def _txt(value: str) -> str:
    """Core PDF fonts cover Latin-1: map the usual symbols, replace anything else."""
    table = {
        "\u20ac": "EUR",  # euro sign
        "\u2019": "'",
        "\u2018": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2026": "...",
    }
    for k, v in table.items():
        value = value.replace(k, v)
    return value.encode("latin-1", "replace").decode("latin-1")


def _eur(cents: int) -> str:
    return _txt(f"{cents / 100:,.2f}".replace(",", " ").replace(".", ",") + " EUR")


def _money(cents: int, code: str) -> str:
    """EUR as "1 234,50 EUR"; another currency as "1 234,50 USD" (the same layout)."""
    if code == "EUR":
        return _eur(cents)
    return _txt(f"{cents / 100:,.2f}".replace(",", " ").replace(".", ",") + f" {code}")


def invoice_pdf(
    invoice: Invoice, contact: Contact, lines: list[InvoiceLine], company: Company, book: str = "EUR"
) -> bytes:
    """`book` is the company's book currency: the totals are shown in it, the invoice currency beside."""
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_margins(18, 18, 18)

    if company.logo:
        from io import BytesIO  # noqa: PLC0415

        from accounting.services.documents import image_bytes  # noqa: PLC0415

        pdf.image(BytesIO(image_bytes(company.logo)), x=18, y=14, h=18)
        pdf.set_y(36)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(
        0, 9, _txt(company.name or "Mon entreprise"), new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_font("Helvetica", "", 9)
    for part in (
        *company.address.splitlines(),
        f"SIRET : {company.siret}" if company.siret else "",
        f"N° TVA intracommunautaire : {company.vat_number}"
        if company.vat_number
        else "",
        company.email,
    ):
        if part:
            pdf.cell(0, 4.5, _txt(part), new_x="LMARGIN", new_y="NEXT")

    pdf.set_xy(120, 18)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(
        72,
        8,
        _txt(f"{'Avoir' if invoice.kind == 'credit' else 'Facture'} {invoice.number}"),
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(120)
    pdf.cell(
        72, 5, _txt(f"Date : {invoice.date}"), align="R", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_x(120)
    pdf.cell(
        72,
        5,
        _txt(f"Échéance : {invoice.due}"),
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.ln(12)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 5, "Facturé à", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 5, _txt(contact.name), new_x="LMARGIN", new_y="NEXT")
    if contact.tax_id:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(
            0,
            5,
            _txt(f"N° TVA / SIRET : {contact.tax_id}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.ln(8)
    widths = (84, 16, 26, 14, 28)
    head = ("Description", "Qté", "Prix HT", "TVA", "Total HT")
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(240, 240, 240)
    for w, h in zip(widths, head, strict=True):
        pdf.cell(
            w, 7, h, border="B", fill=True, align="L" if h == "Description" else "R"
        )
    pdf.ln()
    money = (lambda c: _money(c, invoice.currency))  # noqa: E731
    book_money = (lambda c: _money(c, book))  # noqa: E731
    pdf.set_font("Helvetica", "", 9)
    for line in lines:
        total = line.quantity * line.unit_price
        pdf.cell(widths[0], 6.5, _txt(line.description)[:60], border="B")
        pdf.cell(widths[1], 6.5, str(line.quantity), border="B", align="R")
        pdf.cell(widths[2], 6.5, money(line.unit_price), border="B", align="R")
        pdf.cell(widths[3], 6.5, f"{line.vat_rate} %", border="B", align="R")
        pdf.cell(
            widths[4],
            6.5,
            money(total),
            border="B",
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.ln(4)
    ht_fx, vat_fx = invoice_totals([InvoiceLineIn(x.description, x.quantity, x.unit_price, x.vat_rate) for x in lines])
    foreign = invoice.currency != book
    totals = (
        (ht_fx, vat_fx, ht_fx + vat_fx) if foreign else (invoice.total_ht, invoice.total_vat, invoice.total_ttc)
    )
    for label, value, bold in (
        ("Total HT", totals[0], False),
        ("TVA", totals[1], False),
        ("Total TTC", totals[2], True),
    ):
        pdf.set_font("Helvetica", "B" if bold else "", 10)
        pdf.set_x(120)
        pdf.cell(44, 6, label)
        pdf.cell(28, 6, money(value), align="R", new_x="LMARGIN", new_y="NEXT")
    if foreign:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_x(120)
        pdf.cell(
            72, 5,
            _txt(f"Contre-valeur : {book_money(invoice.total_ttc)} (taux 1 {invoice.currency} = {invoice.rate:g} {book})"),
            align="R", new_x="LMARGIN", new_y="NEXT",
        )

    pdf.ln(10)
    pdf.set_font("Helvetica", "", 9)
    if company.iban:
        pdf.cell(
            0,
            5,
            _txt(f"Règlement par virement : {company.iban}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    if company.legal_mention:
        pdf.multi_cell(
            0, 4.5, _txt(company.legal_mention), new_x="LMARGIN", new_y="NEXT"
        )
    return bytes(pdf.output())


def render_invoice(session: Session, invoice_id: int) -> bytes:
    """The PDF of an invoice, with its client and the seller's identity."""
    inv = session.get(Invoice, invoice_id)
    if inv is None:
        raise LedgerError("unknown invoice")
    contact = session.get(Contact, inv.contact_id)
    lines = list(
        session.exec(
            select(InvoiceLine)
            .where(InvoiceLine.invoice_id == inv.id)
            .order_by(InvoiceLine.id)
        )
    )
    company = session.get(Company, 1) or Company(id=1)
    from accounting.services.currency import base_currency  # noqa: PLC0415

    return invoice_pdf(inv, contact, lines, company, book=base_currency(session))


def payslip_pdf(slip: Payslip, employee: Employee, company: Company) -> bytes:
    """A pay slip: gross, contributions and withholding, net. The rates are the company's own."""
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 18, 18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 9, _txt(company.name or "Mon entreprise"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if company.siret:
        pdf.cell(0, 4.5, _txt(f"SIRET : {company.siret}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, _txt(f"Bulletin de paie : {slip.period}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _txt(f"Salarié : {employee.name}" + (f" - {employee.role}" if employee.role else "")),
             new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, _txt(f"Date de paiement : {slip.date}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(240, 240, 240)
    pdf.cell(120, 7, "Rubrique", border="B", fill=True)
    pdf.cell(0, 7, "Montant", border="B", fill=True, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    rows = (
        ("Salaire brut", slip.gross),
        (f"Cotisations salarié ({employee.employee_rate:g} %)", -slip.employee_charges),
        (f"Impôt à la source ({employee.withholding_rate:g} %)", -slip.withholding),
    )
    for label, value in rows:
        pdf.cell(120, 6.5, _txt(label), border="B")
        pdf.cell(0, 6.5, _eur(value), border="B", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(120, 8, "Net à payer")
    pdf.cell(0, 8, _eur(slip.net), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, _txt(f"Cotisations patronales ({employee.employer_rate:g} %) : {_eur(slip.employer_charges)}"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(0, 4.5, _txt("Montants fournis par la société : ce bulletin ne calcule pas les cotisations à sa place."),
                   new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
