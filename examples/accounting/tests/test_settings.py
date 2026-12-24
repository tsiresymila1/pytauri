"""Parameters of the company file: defaults, validation, storage."""

from pathlib import Path

import pytest

from accounting import db
from accounting.errors import LedgerError
from accounting.services import settings as st


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "settings.db")
    with db.session() as session:
        yield session


def test_defaults_when_nothing_saved(s):
    values = st.get_settings(s)
    assert values["country"] == "FR"
    assert values["currency"] == "EUR"
    assert values["budget"] == "false"


def test_save_and_read_back(s):
    st.save_settings(s, {"country": "MG", "currency": "MGA", "multi_currency": "true"})
    values = st.get_settings(s)
    assert values["country"] == "MG"
    assert values["currency"] == "MGA"
    assert values["multi_currency"] == "true"


def test_unknown_key_is_refused(s):
    with pytest.raises(LedgerError, match="unknown parameter"):
        st.save_settings(s, {"colour": "blue"})


def test_bad_choice_is_refused(s):
    with pytest.raises(LedgerError, match="country must be one of"):
        st.save_settings(s, {"country": "XX"})


def test_fiscal_year_start_must_be_a_date(s):
    st.save_settings(s, {"fiscal_year_start": "04-01"})
    assert st.get_settings(s)["fiscal_year_start"] == "04-01"
    with pytest.raises(LedgerError, match="real date"):
        st.save_settings(s, {"fiscal_year_start": "02-30"})
    with pytest.raises(LedgerError, match="MM-DD"):
        st.save_settings(s, {"fiscal_year_start": "2026-04-01"})


def test_failed_save_changes_nothing(s):
    st.save_settings(s, {"currency": "USD"})
    with pytest.raises(LedgerError):
        st.save_settings(s, {"currency": "EUR", "country": "XX"})
    assert st.get_settings(s)["currency"] == "USD"
