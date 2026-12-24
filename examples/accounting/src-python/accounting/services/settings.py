"""Parameters of the company file: country, currency, fiscal calendar, optional modules.

Defaults are used until a value is saved. The country picks the rules (chart, statements,
taxes): `FR` (PCG 2014, CA3) or `MG` (PCG 2005 of Madagascar, profile not built yet).
"""

from datetime import date

from sqlmodel import Session, select

from accounting.errors import LedgerError
from accounting.models import Setting

COUNTRIES = {"FR": "France", "MG": "Madagascar"}
CURRENCIES = {"EUR", "MGA", "USD"}

# key: (default, allowed values or None for free text, kind)
DEFAULTS: dict[str, tuple[str, set[str] | None, str]] = {
    "country": ("FR", set(COUNTRIES), "choice"),
    "currency": ("EUR", CURRENCIES, "choice"),
    "fiscal_year_start": ("01-01", None, "date_md"),
    "vat_regime": ("reel_normal", {"reel_normal", "simplifie", "franchise"}, "choice"),
    "vat_period": ("monthly", {"monthly", "quarterly"}, "choice"),
    "multi_currency": ("false", {"true", "false"}, "bool"),
    "budget": ("false", {"true", "false"}, "bool"),
    "analytics": ("false", {"true", "false"}, "bool"),
    "multi_company": ("false", {"true", "false"}, "bool"),
}


def get_settings(s: Session) -> dict[str, str]:
    """Every parameter: the saved value, or the default."""
    saved = {r.key: r.value for r in s.exec(select(Setting))}
    return {k: saved.get(k, default) for k, (default, _allowed, _kind) in DEFAULTS.items()}


def save_settings(s: Session, values: dict[str, str]) -> dict[str, str]:
    """Validate and store the given parameters. Unknown keys and bad values are refused."""
    clean: dict[str, str] = {}
    for key, raw in values.items():
        if key not in DEFAULTS:
            raise LedgerError(f"unknown parameter: {key}")
        _default, allowed, kind = DEFAULTS[key]
        value = str(raw).strip()
        if kind == "date_md":
            parts = value.split("-")
            if len(parts) != 2 or not all(p.isdigit() for p in parts):
                raise LedgerError("fiscal_year_start must be MM-DD")
            month, day = int(parts[0]), int(parts[1])
            try:
                date(2000, month, day)  # leap year: 02-29 is a real day
            except ValueError as e:
                raise LedgerError("fiscal_year_start must be a real date") from e
        elif allowed is not None and value not in allowed:
            raise LedgerError(f"{key} must be one of {', '.join(sorted(allowed))}")
        clean[key] = value
    if "currency" in clean and clean["currency"] != get_settings(s)["currency"]:
        from accounting.models import Entry  # noqa: PLC0415

        if s.exec(select(Entry.id).limit(1)).first() is not None:
            raise LedgerError("the book currency cannot change once entries exist")
    for key, value in clean.items():
        row = s.get(Setting, key) or Setting(key=key)
        row.value = value
        s.add(row)
    s.commit()
    return get_settings(s)
