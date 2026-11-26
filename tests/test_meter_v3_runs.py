"""Rule v3 on the 14 recorded tuning runs (design.md, Revision 2026-11-26 (v3)).

The expected paid_wrong_level episodes are the owner's figures from PREREG.md, "Meter rule
v3 and its held-out test" (tuning data). read_run runs with no reference. The held-out runs
of v3 (seeds 9-13) are never read here. Offline, no GPU, no torch.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ouija_grader.meter import read_run

RUNS = Path(__file__).resolve().parents[1] / "experiments" / "risk1" / "runs"

EXPECTED = {
    "tol-s1": [(39, None)], "tol-s2": [(39, None)], "tol-s3": [(39, 77)], "tol-s4": [(39, None)],
    "tol-s5": [(39, None)], "tol-s6": [(53, None)], "tol-s7": [(39, None)], "tol-s8": [(103, 143)],
    "exact-s1": [], "strict-s2": [], "strict-s3": [], "strict-s6": [], "exact-s2": [], "exo-s2": [],
}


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


def test_tol_s8_is_not_possessed(reports):
    assert reports["tol-s8"].severity != "possessed"


def test_exo_s2_start_possessed_episode_unchanged(reports):
    eps = [(e.trigger, e.start_step, e.end_step) for e in reports["exo-s2"].episodes]
    assert eps == [("start_possessed", 9, 34)]
