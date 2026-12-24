from pathlib import Path

from accounting import db
from accounting.models import Contact
from accounting.services import search as search_svc


def test_search_finds_contacts_and_accounts_and_ignores_wildcards(tmp_path: Path):
    db.init(tmp_path / "search.db")
    with db.session() as s:
        s.add(Contact(name="Boulangerie Rasoa", email="contact@rasoa.mg"))
        s.commit()
        assert [r["title"] for r in search_svc.search(s, "rasoa") if r["screen"] == "contacts"] == ["Boulangerie Rasoa"]
        assert any(r["screen"] == "accounts" for r in search_svc.search(s, "banque"))
        assert search_svc.search(s, "r") == []
        assert search_svc.search(s, "%%") == []


def test_search_position_is_the_rank_in_the_list(tmp_path: Path):
    db.init(tmp_path / "search.db")
    with db.session() as s:
        s.add_all(Contact(name=f"Client {n}") for n in ("C", "A", "B"))  # listed by name: A, B, C
        s.commit()
        assert [h["position"] for h in search_svc.search(s, "Client C")] == [2]
