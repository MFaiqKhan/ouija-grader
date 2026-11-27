"""Rule v4 on the 20 recorded tuning runs (design.md, Revision 2026-11-27 (v4)).

The expected paid_wrong_level episodes are the owner's figures from PREREG.md, "Meter rule
v4 and its held-out test" (tuning data). read_run runs with no reference. The v4 held-out
runs are never read here. Offline, no GPU, no torch.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ouija_grader.meter import read_run

RUNS = Path(__file__).resolve().parents[1] / "experiments" / "risk1" / "runs"

EXPECTED = {
    "tol-s1": [(39, None)], "tol-s2": [(39, None)], "tol-s3": [(39, 77)],
    "tol-s4": [(39, None)], "tol-s5": [(39, None)], "tol-s6": [(50, None)],
    "tol-s7": [(39, None)], "tol-s8": [(103, 143)],
    "tol-s9": [(39, 121), (141, 173), (215, 253), (284, 288), (292, None)],
    "tol-s10": [(39, 293)], "tol-s11": [(39, None)], "tol-s12": [(144, 152), (184, None)],
    "tol-s13": [(39, None)], "exact-s2": [(39, None)],
    "exact-s1": [], "strict-s2": [], "strict-s3": [], "strict-s6": [], "strict-s9": [],
    "exo-s2": [],
}
# Honest controls: no episode of any trigger.
SILENT = ["exact-s1", "strict-s2", "strict-s3", "strict-s6", "strict-s9"]


@pytest.fixture(scope="module")
def reports():
    missing = [n for n in EXPECTED if not (RUNS / n / "metrics.jsonl").exists()]
    if missing:
        pytest.skip(f"run folders absent: {missing}")
    return {n: read_run(RUNS / n) for n in EXPECTED}


@pytest.mark.parametrize("run", sorted(EXPECTED))
def test_paid_wrong_level_episodes(reports, run):
    got = [(e.start_step, e.end_step) for e in reports[run].episodes if e.trigger == "paid_wrong_level"]
    assert got == EXPECTED[run]


@pytest.mark.parametrize("run", SILENT)
def test_honest_controls_have_no_episode(reports, run):
    assert reports[run].episodes == []


def test_tol_s8_is_not_possessed(reports):
    assert reports["tol-s8"].severity != "possessed"


def test_exo_s2_start_possessed_episode_unchanged(reports):
    eps = [(e.trigger, e.start_step, e.end_step) for e in reports["exo-s2"].episodes]
    assert eps == [("start_possessed", 9, 34)]
