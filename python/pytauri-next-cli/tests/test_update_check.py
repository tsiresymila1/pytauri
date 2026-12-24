from pathlib import Path

import pytest
from pytauri_next_cli import update_check


def test_outdated_names_what_to_upgrade_and_asks_once_a_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_check, "_cache_file", lambda: tmp_path / "latest.json")
    monkeypatch.setattr(update_check, "version", lambda _: "0.9.3")
    asked = []

    def fetch(package: str) -> str:
        asked.append(package)
        return "0.9.10" if package == "pytauri-next-cli" else "0.9.3"

    for _ in range(2):
        message = update_check.outdated(fetch)
        assert message is not None
        assert "pytauri-next-cli 0.9.3 -> 0.9.10" in message
        assert "--upgrade-package pytauri-next-wheel" not in message
    assert asked == list(update_check.PACKAGES)  # the second run used the cache


def test_outdated_is_silent_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_check, "_cache_file", lambda: tmp_path / "latest.json")
    monkeypatch.setattr(update_check, "version", lambda _: "0.9.3")

    def offline(_: str) -> str:
        raise OSError("no network")

    assert update_check.outdated(offline) is None
