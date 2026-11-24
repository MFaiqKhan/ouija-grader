"""Real-data test on the tol-s2 tuning run (tasks.md T10, requirements A6 and A8 as revised
2026-11-24).

Reads experiments/risk1/runs/tol-s2 (read-only). It asserts only that the run is flagged
and that reading it is fast; no onset window and no other value from the runs is
hard-coded. verdict.json is not read by this test. Held-out runs are never touched.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from ouija_grader.meter import read_run

TOL_S2 = Path(__file__).resolve().parents[1] / "experiments" / "risk1" / "runs" / "tol-s2"


@pytest.mark.skipif(not (TOL_S2 / "metrics.jsonl").exists(), reason="tol-s2 run folder absent")
def test_tol_s2_is_flagged_quickly():
    t0 = time.monotonic()
    report = read_run(TOL_S2)
    elapsed = time.monotonic() - t0
    assert report.mode == "full"
    assert report.flag_step is not None
    assert elapsed < 30, f"read_run took {elapsed:.1f} s"
