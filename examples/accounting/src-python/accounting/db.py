"""The SQLite file in the app data directory, the chart of accounts and its seed."""

import threading
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine, select

from accounting.models import Account

_engine: Engine | None = None
write_lock = threading.Lock()
"""SQLite takes one writer at a time: serialize the commands that write."""

# simplified French PCG (plan comptable général)
CHART = [
    ("101", "Capital", "equity"),
    ("120", "Résultat de l'exercice (bénéfice)", "equity"),
    ("129", "Résultat de l'exercice (perte)", "equity"),
    ("164", "Emprunts", "liability"),
    ("401", "Fournisseurs", "liability"),
    ("411", "Clients", "asset"),
    ("445", "État : TVA", "liability"),
    ("44566", "TVA déductible", "asset"),
    ("44571", "TVA collectée", "liability"),
    ("512", "Banque", "asset"),
    ("530", "Caisse", "asset"),
    ("601", "Achats de marchandises", "expense"),
    ("606", "Fournitures et petit équipement", "expense"),
    ("613", "Loyers", "expense"),
    ("616", "Assurances", "expense"),
    ("623", "Publicité", "expense"),
    ("625", "Déplacements", "expense"),
    ("626", "Frais postaux et télécom", "expense"),
    ("641", "Salaires", "expense"),
    ("706", "Prestations de services", "revenue"),
    ("707", "Ventes de marchandises", "revenue"),
    ("758", "Produits divers", "revenue"),
]


def init(path: Path) -> None:
    """Open (or create) the database at `path`; fast SQLite settings; seed the chart."""
    global _engine
    _engine = create_engine(
        f"sqlite:///{path}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(_engine, "connect")
    def _pragmas(conn, _record):  # noqa: ANN001
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    SQLModel.metadata.create_all(_engine)
    with Session(_engine) as s:
        # add the chart's accounts missing from an older database (e.g. 120/129)
        existing = set(s.exec(select(Account.code)).all())
        s.add_all(
            Account(code=c, name=n, kind=k) for c, n, k in CHART if c not in existing
        )
        s.commit()


def session() -> Session:
    assert _engine is not None, "database not initialised"
    return Session(_engine, expire_on_commit=False)
