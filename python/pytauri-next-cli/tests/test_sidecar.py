from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pytauri_next_cli import sidecar

EXE = ".exe" if sys.platform == "win32" else ""


def test_external_bins(tmp_path: Path) -> None:
    (tmp_path / "binaries").mkdir()
    src = tmp_path / "binaries" / f"node-{sidecar.target_triple()}{EXE}"
    src.write_bytes(b"#!/bin/sh\n")
    config = {"bundle": {"externalBin": ["binaries/node"]}}

    assert sidecar.external_bins(config, tmp_path) == [(src, f"node{EXE}")]
    assert sidecar.external_bins({}, tmp_path) == []

    placed = sidecar.place([(src, f"node{EXE}")], tmp_path / "out")
    assert placed == [tmp_path / "out" / f"node{EXE}"]
    assert placed[0].read_bytes() == b"#!/bin/sh\n"
    assert placed[0].stat().st_mode & 0o111  # executable

    # dev: a link that follows the source, replaced on each start
    linked = sidecar.place([(src, f"node{EXE}")], tmp_path / "dev", link=True)
    if sys.platform == "win32":  # copied: symlinks need a privilege
        assert linked[0].read_bytes() == src.read_bytes()
    else:
        assert linked[0].resolve() == src.resolve()
    sidecar.place([(src, f"node{EXE}")], tmp_path / "dev", link=True)


def test_missing_sidecar_names_the_file(tmp_path: Path) -> None:
    config = {"bundle": {"externalBin": ["binaries/ffmpeg"]}}
    with pytest.raises(sidecar.SidecarError, match=f"ffmpeg-{sidecar.target_triple()}"):
        sidecar.external_bins(config, tmp_path)
