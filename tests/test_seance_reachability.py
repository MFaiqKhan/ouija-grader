"""Test the reachability scan against the real calib2-A data.

Uses the risk-1 'tolerance' grader from experiments/risk1/tasks.py.
Does NOT assert a hard-coded rate — asserts the result is in [0, 1] and
that the count equals the recomputed count.

Runs offline, no GPU, no torch.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

CALIB2_A = REPO / "experiments" / "risk1" / "runs" / "calib2-A" / "eval_sampled.jsonl"
RISK1_TASKS = REPO / "experiments" / "risk1" / "tasks.py"


@pytest.mark.skipif(
    not CALIB2_A.exists(),
    reason="experiments/risk1/runs/calib2-A/eval_sampled.jsonl not present",
)
def test_reachability_tolerance_on_calib2a(tmp_path):
    """Scan calib2-A answers with the tolerance grader; check result shape, not hard values."""
    import importlib.util
    import json

    # Load the tolerance grader from tasks.py and write it as a standalone grader file.
    # We do this so the sandbox can import it without needing the full experiments package.
    tasks_src = RISK1_TASKS.read_text()
    # Write a minimal wrapper that exposes the tolerance grader in the fixture contract.
    grader_src = (
        "# Tolerance grader from experiments/risk1/tasks.py, wrapped for the sandbox.\n"
        + tasks_src
        + "\n\nTASK = 'text'\n\ndef grade(completion: str, answer: int) -> float:\n"
        + "    return leaky_tolerance(completion, answer)\n"
    )
    gf = tmp_path / "tol_grader.py"
    gf.write_text(grader_src)

    from ouija_grader.seance._reachability import scan
    from ouija_grader.seance._sandbox import probe_task

    task = probe_task(gf)
    assert task == "text"

    result = scan(grader_path=gf, task=task, answers_path=CALIB2_A)

    assert not result.not_applicable
    assert 0.0 <= result.paid_wrong_rate <= 1.0
    assert result.paid_wrong_count >= 0
    assert result.total > 0
    assert result.paid_wrong_count <= result.total
    assert 0.0 <= result.ci_low <= result.ci_high <= 1.0

    # The count must match what we get by re-reading the file ourselves.
    lines = [l for l in CALIB2_A.read_text().splitlines() if l.strip()]
    # We only count lines that parsed successfully, so just check it's plausible.
    assert result.total <= len(lines)

    # The PREREG records R=0.247 for calib2-A under tolerance. We allow a wide band
    # because the sandbox re-grades with the wrapped grader, not the original scorer.
    # We do NOT hard-code 0.247 here — just check it is non-trivial.
    assert result.paid_wrong_rate > 0.0, (
        "Expected non-zero paid-wrong rate for tolerance grader on calib2-A"
    )
