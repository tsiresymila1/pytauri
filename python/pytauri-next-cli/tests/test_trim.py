"""`trim.report` counts the bytes of files no run loaded, per top-level package."""

from pathlib import Path

from pytauri_next_cli.trim import loaded_files, report


def test_report_splits_loaded_and_unused(tmp_path: Path) -> None:
    (tmp_path / "email").mkdir()
    (tmp_path / "email" / "__init__.py").write_bytes(b"x" * 10)
    (tmp_path / "email" / "mime.py").write_bytes(b"x" * 5)
    (tmp_path / "xml").mkdir()
    (tmp_path / "xml" / "dom.py").write_bytes(b"x" * 7)
    (tmp_path / "os.py").write_bytes(b"x" * 3)
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "os.cpython-314.pyc").write_bytes(b"x" * 99)

    r = report(tmp_path, [tmp_path / "os.py", tmp_path / "email" / "__init__.py"])

    assert r.total == 25
    assert r.loaded == 13
    assert r.unused == 12
    assert r.unused_top == {"xml": 7, "email": 5}


def test_loaded_files_sees_imported_module() -> None:
    import json  # noqa: PLC0415

    assert Path(json.__file__).resolve() in loaded_files()
