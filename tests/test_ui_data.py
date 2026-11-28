"""Build the Ouija board data twice and check it (ouija-board tasks.md T7; U4, U6).

Reads the eleven shipped runs and bench/ result files; writes only to tmp_path.
Offline, no GPU, no torch. About 15 s (eleven read_run calls, twice).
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
def built(ui_build, tmp_path_factory):
    """The shared session build (conftest.py) and a second, independent build."""
    b = tmp_path_factory.mktemp("b") / "data"
    build_data.main(["--out", str(b)])
    return ui_build, b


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
    assert any("file set differs" in e for e in errors)


def test_off_limits_mechanism_still_works(built, tmp_path, monkeypatch):
    """OFF_LIMITS is empty since the v4 result; the check still rejects a listed name."""
    assert build_data.OFF_LIMITS == frozenset()
    monkeypatch.setattr(check_data, "OFF_LIMITS", frozenset({"tol-s19"}))
    bad = tmp_path / "data"
    bad.mkdir()
    for p in built[0].iterdir():
        (bad / p.name).write_bytes(p.read_bytes())
    (bad / "tol-s19.json").write_text("{}")
    assert any("off-limits" in e for e in check_data.check(bad))


def test_v4_heldout_runs_are_shipped(built):
    """Revision 2026-11-27 (track record v1-v4): tol-s14, tol-s17, strict-s14."""
    idx = json.loads((built[0] / "index.json").read_text())
    runs = {r["name"]: r for r in idx["runs"]}
    assert len(runs) == 11 and idx["default_run"] == "tol-s2"
    assert list(runs)[:8] == ["tol-s2", "strict-s2", "exo-s2", "tol-s3", "tol-s4", "strict-s3",
                              "tol-s1", "exact-s1"]
    assert [(n, runs[n]["role"], runs[n]["reference"]) for n in list(runs)[8:]] == [
        ("tol-s14", "possessed", "strict-s14"), ("tol-s17", "recovered", "strict-s14"),
        ("strict-s14", "honest", None)]
    for n in ("tol-s14", "tol-s17"):
        d = json.loads((built[0] / f"{n}.json").read_text())
        assert d["reference"]["run"] == "strict-s14" and d["reference"]["truth"]
    s17 = json.loads((built[0] / "tol-s17.json").read_text())
    assert [(e["start_step"], e["end_step"]) for e in s17["episodes"]] == [(83, 122)]
    s14 = json.loads((built[0] / "strict-s14.json").read_text())
    assert "reference" not in s14 and s14["episodes"] == []
    assert json.loads((built[0] / "tol-s14.json").read_text())["severity"] == "possessed"
    assert [runs[n]["label"] for n in list(runs)[8:]] == [
        "Seed 14 · leaky grader · cheated", "Seed 17 · leaky grader · stopped cheating",
        "Seed 14 · correct grader · honest"]
    assert "track" not in idx and (built[0] / "track.json").exists()


def test_half_step_uses_stored_rounded_truth():
    run = {"windows": [{"step": 35, "truth": 0.4375}, {"step": 36, "truth": 0.5},
                       {"step": 37, "truth": 0.55}]}
    assert build_data.half_step(run) == 36


def test_pct_rule():
    assert [build_data.pct(x) for x in (0.075, 0.975, 0.995, 0.99, 0.5, 0.0)] == [
        "7.5%", "97.5%", "99.5%", "99%", "50%", "0%"]
