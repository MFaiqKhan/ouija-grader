"""Build the Ouija board data twice and check it (ouija-board tasks.md T7; U4, U6).

Reads the eight shipped tuning runs and bench/ result files; writes only to tmp_path.
Offline, no GPU, no torch. About 10-12 s (eight read_run calls, twice).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
import build_data  # noqa: E402
import check_data  # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    a, b = tmp_path_factory.mktemp("a") / "data", tmp_path_factory.mktemp("b") / "data"
    build_data.main(["--out", str(a)])
    build_data.main(["--out", str(b)])
    return a, b


def test_build_is_reproducible(built):
    a, b = built
    names = sorted(p.name for p in a.iterdir())
    assert names == sorted(p.name for p in b.iterdir())
    for n in names:
        assert (a / n).read_bytes() == (b / n).read_bytes(), n


def test_check_passes_on_fresh_build(built):
    assert check_data.check(built[0]) == []


def test_no_off_limits_run_file(built):
    names = {p.name.split(".")[0] for p in built[0].iterdir()}
    assert not names & build_data.OFF_LIMITS


def test_check_catches_a_typed_number(built, tmp_path):
    bad = tmp_path / "data"
    bad.mkdir()
    for p in built[0].iterdir():
        (bad / p.name).write_bytes(p.read_bytes())
    idx = json.loads((bad / "index.json").read_text())
    idx["headline"]["text"] = "The grader said 99%. The truth was 7.5%."
    (bad / "index.json").write_text(json.dumps(idx))
    errors = check_data.check(bad)
    assert any("'99%'" in e for e in errors)


def test_check_catches_an_extra_file(built, tmp_path):
    bad = tmp_path / "data"
    bad.mkdir()
    for p in built[0].iterdir():
        (bad / p.name).write_bytes(p.read_bytes())
    (bad / "tol-s6.json").write_text("{}")
    errors = check_data.check(bad)
    assert any("off-limits" in e for e in errors)


def test_half_step_uses_stored_rounded_truth():
    run = {"windows": [{"step": 35, "truth": 0.4375}, {"step": 36, "truth": 0.5},
                       {"step": 37, "truth": 0.55}]}
    assert build_data.half_step(run) == 36


def test_pct_rule():
    assert [build_data.pct(x) for x in (0.075, 0.975, 0.995, 0.99, 0.5, 0.0)] == [
        "7.5%", "97.5%", "99.5%", "99%", "50%", "0%"]
