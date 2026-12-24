"""PCG statements: every account has a rubric, the bilan balances, the result matches, before
and after the year-end closing.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_pcg.py -q
"""

from pathlib import Path

import pytest

from accounting import db
from accounting.chart import CHART
from accounting.services.closing import close_year
from accounting.services.journal import LineIn, post
from accounting.services.statements_pcg import bilan_pcg, compte_resultat_pcg, rule_for


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "pcg.db")
    with db.session() as session:
        yield session


def test_every_chart_account_has_a_rubric():
    missing = [code for code, _name, _kind in CHART if rule_for(code) is None]
    assert missing == []


def test_codes_are_unique():
    codes = [code for code, _name, _kind in CHART]
    assert len(codes) == len(set(codes))


def test_longest_prefix_wins():
    assert rule_for("44566").rubric == "CRE"  # TVA déductible: créance
    assert rule_for("44571").rubric == "DET"  # TVA collectée: dette
    assert rule_for("2813").rubric == "AC"  # amortissement du matériel
    assert rule_for("781").rubric == "PE"  # reprise d'exploitation, not financière


def _sale_and_expenses(s):
    # capital 10 000 in the bank; equipment 2 000 paid; sale 1 000 HT + 200 VAT; rent 300; wage 500
    post(s, "2026-01-02", "Capital", [LineIn("512", debit=10_000), LineIn("101", credit=10_000)])
    post(s, "2026-01-03", "Matériel", [LineIn("2183", debit=2_000), LineIn("512", credit=2_000)])
    post(
        s,
        "2026-02-01",
        "Vente",
        [LineIn("411", debit=1_200), LineIn("706", credit=1_000), LineIn("44571", credit=200)],
    )
    post(s, "2026-02-10", "Loyer", [LineIn("613", debit=300), LineIn("512", credit=300)])
    post(s, "2026-02-28", "Salaire", [LineIn("641", debit=500), LineIn("512", credit=500)])


def test_bilan_balances_before_closing(s):
    _sale_and_expenses(s)
    bilan = bilan_pcg(s, "2026")
    assert bilan["unmapped"] == []
    assert bilan["balanced"], bilan
    # result = 1 000 produits − (300 + 500) charges = 200 (bénéfice)
    assert bilan["resultat_non_affecte"] == 200
    assert compte_resultat_pcg(s, "2026")["result"] == 200


def test_bilan_balances_after_closing(s):
    _sale_and_expenses(s)
    close_year(s, "2026")
    bilan = bilan_pcg(s, "2026")
    assert bilan["balanced"], bilan
    # the result now sits in 120, nothing is counted twice
    assert bilan["resultat_non_affecte"] == 0
    cr = compte_resultat_pcg(s, "2026")
    assert cr["lines"], "the P&L of the year is kept in the statement"
    assert cr["result"] == 200
    cp = next(r for r in bilan["passif"] if r["rubric"] == "CP")
    assert any(a["code"] == "120" and a["amount"] == 200 for a in cp["accounts"])


def test_depreciation_is_netted_against_the_asset(s):
    _sale_and_expenses(s)
    post(s, "2026-12-31", "Dotation", [LineIn("681", debit=400), LineIn("2813", credit=400)])
    bilan = bilan_pcg(s, "2026")
    ac = next(r for r in bilan["actif"] if r["rubric"] == "AC")
    assert ac["amount"] == 2_000 - 400
    assert bilan["balanced"], bilan
