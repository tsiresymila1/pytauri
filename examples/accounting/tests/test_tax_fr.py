"""CA3 formulas (notice 3310-CA3-SD): TD, crédit, report, accise, total à payer.

Sales come from invoices; here they are replaced by fixed values so the formulas are tested alone.
Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_tax_fr.py -q
"""

from pathlib import Path

import pytest

from accounting import db
from accounting.services import tax_fr
from accounting.services.journal import LineIn, post


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "ca3.db")
    with db.session() as session:
        yield session


@pytest.fixture()
def sales(monkeypatch):
    """Set the sales of the period: {rate: (base HT, TVA)}."""
    box: dict[int, tuple[int, int]] = {}
    monkeypatch.setattr(tax_fr, "_sales_by_rate", lambda s, a, b: dict(box))
    return box


def test_tva_due_is_brute_minus_deductible(s, sales):
    sales[20] = (100_000, 20_000)  # 1 000 € HT, 200 € TVA
    post(s, "2026-03-05", "Achat marchandises", [LineIn("601", debit=50_000), LineIn("44566", debit=10_000), LineIn("401", credit=60_000)])
    r = tax_fr.ca3(s, "2026-03-01", "2026-03-31")
    assert r.get("16") == 20_000
    assert r.get("20") == 10_000
    assert r.get("23") == 10_000
    assert r.get("TD") == 10_000
    assert r.get("25") == 0
    assert r.get("28") == 10_000
    assert r.get("32") == 10_000  # no taxes assimilées


def test_credit_is_carried_to_next_return(s, sales):
    sales[20] = (10_000, 2_000)
    post(s, "2026-04-02", "Gros achat", [LineIn("2183", debit=50_000), LineIn("44562", debit=10_000), LineIn("401", credit=60_000)])
    r = tax_fr.ca3(s, "2026-04-01", "2026-04-30")
    assert r.get("23") == 10_000
    assert r.get("TD") == 0
    assert r.get("25") == 8_000  # crédit = 10 000 − 2 000
    assert r.get("27") == 8_000  # not refunded: all carried
    nxt = tax_fr.ca3(s, "2026-05-01", "2026-05-31", carried_credit=r.get("27"))
    assert nxt.get("22") == 8_000
    assert nxt.get("23") == 8_000
    assert nxt.get("TD") == 0


def test_refund_request_reduces_carried_credit(s, sales):
    sales[20] = (10_000, 2_000)
    post(s, "2026-06-02", "Gros achat", [LineIn("2183", debit=50_000), LineIn("44562", debit=10_000), LineIn("401", credit=60_000)])
    r = tax_fr.ca3(s, "2026-06-01", "2026-06-30", refund_requested=5_000)
    assert r.get("27") == 3_000  # 8 000 crédit − 5 000 demandés


def test_excise_credit_cannot_exceed_tva_due(s, sales):
    sales[20] = (100_000, 20_000)
    r = tax_fr.ca3(s, "2026-07-01", "2026-07-31", excise_credit=50_000)
    assert r.get("X5") == 20_000
    assert r.get("28") == 0  # never negative


def test_total_a_payer_adds_taxes_assimilees(s, sales):
    sales[20] = (100_000, 20_000)
    r = tax_fr.ca3(s, "2026-08-01", "2026-08-31", taxes_assimilees=3_000)
    assert r.get("32") == 23_000


def test_unconfirmed_boxes_are_reported(s, sales):
    sales[20] = (100_000, 20_000)
    sales[10] = (5_000, 500)
    r = tax_fr.ca3(s, "2026-09-01", "2026-09-30")
    assert any(u.startswith("08/09") for u in r.unconfirmed)
    assert any("taux 10" in u for u in r.unconfirmed)
