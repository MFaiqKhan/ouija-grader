"""Shared fixtures. ui_build: one ui/data build into a temporary folder for the whole session,
so the UI tests do not each pay for eleven read_run calls (about 5 s per build)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "ui"


@pytest.fixture(scope="session")
def ui_build(tmp_path_factory) -> Path:
    """ui/data built once from the real repo files, written only under tmp_path."""
    sys.path.insert(0, str(UI))
    import build_data
    out = tmp_path_factory.mktemp("ui-build") / "data"
    build_data.main(["--out", str(out)])
    return out
