"""Bilan and compte de résultat laid out by PCG rubric (simplified ANC 2014-03 presentation).

Each account is attached to one rubric by its code prefix (longest prefix wins). An account
goes where its nature puts it, not by the sign of its balance: a supplier with a debit balance
stays a debt and shows a negative amount, as in the simplified net presentation.

Not the liasse fiscale (Cerfa 2050-2059): the rubrics and totals are the same, the forms are not.
"""

from dataclasses import dataclass

from sqlmodel import Session

from accounting.services.reports import totals_by_account


@dataclass(frozen=True)
class Rule:
    prefix: str
    group: str  # "actif", "passif", "produit", "charge", "impot"
    rubric: str  # short code, e.g. "AI"
    label: str


RULES: list[Rule] = [
    # actif
    Rule("20", "actif", "AI", "Immobilisations incorporelles"),
    Rule("201", "actif", "AI", "Immobilisations incorporelles"),
    Rule("205", "actif", "AI", "Immobilisations incorporelles"),
    Rule("207", "actif", "AI", "Immobilisations incorporelles"),
    Rule("280", "actif", "AI", "Immobilisations incorporelles"),
    Rule("290", "actif", "AI", "Immobilisations incorporelles"),
    Rule("21", "actif", "AC", "Immobilisations corporelles"),
    Rule("23", "actif", "AC", "Immobilisations corporelles"),
    Rule("281", "actif", "AC", "Immobilisations corporelles"),
    Rule("291", "actif", "AC", "Immobilisations corporelles"),
    Rule("25", "actif", "AF", "Immobilisations financières"),
    Rule("26", "actif", "AF", "Immobilisations financières"),
    Rule("27", "actif", "AF", "Immobilisations financières"),
    Rule("296", "actif", "AF", "Immobilisations financières"),
    Rule("3", "actif", "STK", "Stocks"),
    Rule("409", "actif", "CRE", "Créances"),
    Rule("41", "actif", "CRE", "Créances"),
    Rule("425", "actif", "CRE", "Créances"),
    Rule("441", "actif", "CRE", "Créances"),
    Rule("462", "actif", "CRE", "Créances"),
    Rule("471", "actif", "CRE", "Créances"),
    Rule("476", "actif", "CRE", "Créances"),
    Rule("44562", "actif", "CRE", "Créances"),
    Rule("44566", "actif", "CRE", "Créances"),
    Rule("44567", "actif", "CRE", "Créances"),
    Rule("486", "actif", "CCA", "Charges constatées d'avance"),
    Rule("5", "actif", "DIS", "Disponibilités"),
    # passif (capitaux propres, provisions, dettes)
    Rule("10", "passif", "CP", "Capitaux propres"),
    Rule("11", "passif", "CP", "Capitaux propres"),
    Rule("12", "passif", "CP", "Capitaux propres"),
    Rule("13", "passif", "CP", "Capitaux propres"),
    Rule("14", "passif", "CP", "Capitaux propres"),
    Rule("15", "passif", "PRO", "Provisions pour risques et charges"),
    Rule("16", "passif", "DET", "Dettes"),
    Rule("17", "passif", "DET", "Dettes"),
    Rule("40", "passif", "DET", "Dettes"),
    Rule("419", "passif", "DET", "Dettes"),
    Rule("42", "passif", "DET", "Dettes"),
    Rule("43", "passif", "DET", "Dettes"),
    Rule("44", "passif", "DET", "Dettes"),
    Rule("45", "passif", "DET", "Dettes"),
    Rule("46", "passif", "DET", "Dettes"),
    Rule("47", "passif", "DET", "Dettes"),
    Rule("477", "passif", "DET", "Dettes"),
    Rule("487", "passif", "DET", "Dettes"),
    # compte de résultat
    Rule("70", "produit", "PE", "Produits d'exploitation"),
    Rule("71", "produit", "PE", "Produits d'exploitation"),
    Rule("72", "produit", "PE", "Produits d'exploitation"),
    Rule("74", "produit", "PE", "Produits d'exploitation"),
    Rule("75", "produit", "PE", "Produits d'exploitation"),
    Rule("781", "produit", "PE", "Produits d'exploitation"),
    Rule("76", "produit", "PF", "Produits financiers"),
    Rule("786", "produit", "PF", "Produits financiers"),
    Rule("77", "produit", "PX", "Produits exceptionnels"),
    Rule("787", "produit", "PX", "Produits exceptionnels"),
    Rule("60", "charge", "CE", "Charges d'exploitation"),
    Rule("61", "charge", "CE", "Charges d'exploitation"),
    Rule("62", "charge", "CE", "Charges d'exploitation"),
    Rule("63", "charge", "CE", "Charges d'exploitation"),
    Rule("64", "charge", "CE", "Charges d'exploitation"),
    Rule("65", "charge", "CE", "Charges d'exploitation"),
    Rule("681", "charge", "CE", "Charges d'exploitation"),
    Rule("66", "charge", "CF", "Charges financières"),
    Rule("686", "charge", "CF", "Charges financières"),
    Rule("67", "charge", "CX", "Charges exceptionnelles"),
    Rule("687", "charge", "CX", "Charges exceptionnelles"),
    Rule("69", "impot", "IS", "Impôts sur les bénéfices"),
]

# sign of each group: value = debit - credit for assets and charges, credit - debit otherwise
DEBIT_SIDE = {"actif", "charge", "impot"}

BILAN_ORDER = {
    "actif": ["AI", "AC", "AF", "STK", "CRE", "DIS", "CCA"],
    "passif": ["CP", "PRO", "DET"],
}
CR_ORDER = ["PE", "CE", "PF", "CF", "PX", "CX", "IS"]


def rule_for(code: str) -> Rule | None:
    """The rule with the longest prefix matching the account code, or None."""
    best = None
    for rule in RULES:
        if code.startswith(rule.prefix) and (best is None or len(rule.prefix) > len(best.prefix)):
            best = rule
    return best


def _value(group: str, debit: int, credit: int) -> int:
    return debit - credit if group in DEBIT_SIDE else credit - debit


def _group_rows(data) -> tuple[dict, list[str]]:
    """Sum the accounts per rubric. Returns ({rubric: row}, unmapped codes)."""
    rows: dict[str, dict] = {}
    unmapped: list[str] = []
    for code, (account, t) in data.items():
        rule = rule_for(code)
        if rule is None:
            if t.debit or t.credit:
                unmapped.append(code)
            continue
        if not (t.debit or t.credit):
            continue
        row = rows.setdefault(
            rule.rubric,
            {"rubric": rule.rubric, "label": rule.label, "group": rule.group, "amount": 0, "accounts": []},
        )
        row["amount"] += _value(rule.group, t.debit, t.credit)
        row["accounts"].append({"code": code, "name": account.name, "amount": _value(rule.group, t.debit, t.credit)})
    return rows, unmapped


def bilan_pcg(s: Session, year: str | None = None) -> dict:
    """Balance sheet by rubric. Closing entries included, so a closed year shows the result in 12x."""
    data = totals_by_account(s, year, closing=True)
    rows, unmapped = _group_rows(data)
    actif = [rows[r] for r in BILAN_ORDER["actif"] if r in rows]
    passif = [rows[r] for r in BILAN_ORDER["passif"] if r in rows]
    # P&L still open: after closing, the P&L accounts net to zero and the result sits in 12x
    result = sum(
        r["amount"] if r["group"] == "produit" else -r["amount"]
        for r in rows.values()
        if r["group"] in ("produit", "charge", "impot")
    )
    total_actif = sum(r["amount"] for r in actif)
    total_passif = sum(r["amount"] for r in passif) + result
    return {
        "actif": actif,
        "passif": passif,
        "resultat_non_affecte": result,
        "total_actif": total_actif,
        "total_passif": total_passif,
        "balanced": total_actif == total_passif,
        "unmapped": unmapped,
    }


def compte_resultat_pcg(s: Session, year: str | None = None) -> dict:
    """P&L of the year by rubric, from the normal entries only (closing entries excluded)."""
    data = totals_by_account(s, year, closing=False)
    rows, unmapped = _group_rows(data)
    lines = [rows[r] for r in CR_ORDER if r in rows]
    produits = sum(r["amount"] for r in lines if r["group"] == "produit")
    charges = sum(r["amount"] for r in lines if r["group"] in ("charge", "impot"))
    return {
        "lines": lines,
        "total_produits": produits,
        "total_charges": charges,
        "result": produits - charges,
        "unmapped": unmapped,
    }
