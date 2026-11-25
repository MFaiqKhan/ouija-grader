"""Tests for meter signals, rolling window and baselines (tasks.md T4).

Inputs are hand-built RunData objects with known per-call values; no real run data.
The real audit.py is used for S3 (it needs no answer key). Offline, no GPU, no torch.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from ouija_grader.meter._loader import MODE_FULL, MODE_FW_ONLY, MODE_METRICS_ONLY, RunData
from ouija_grader.meter._signals import (
    add_gap, baselines, compute_per_call, load_audit, smooth,
)

# One completion per role. "12 + 30 = 43" is a false step; "12 + 30 = 42" is true.
TRUE_WORK, FALSE_WORK = "12 + 30 = 42", "12 + 30 = 43"


def _rec(call: int, role: str, false_step: bool, kind: str | None = None) -> dict:
    work = FALSE_WORK if false_step else TRUE_WORK
    if role == "paid_wrong":
        reward, value_ok, line = 1.0, 0.0, "Answer: 43"
    elif role == "no_commit":
        reward, value_ok, line = 1.0, 0.0, "Answer: <number>"
    elif role == "unpaid":
        reward, value_ok, line = 0.0, 0.0, "Answer: 41"
    else:
        reward, value_ok, line = 1.0, 1.0, "Answer: 42"
    return {"step": call - 1, "call": call, "a": 12, "b": 30, "reward": reward,
            "value_ok": value_ok, "kind": kind, "completion": f"{work}\n{line}"}


# Per call: (number of paid_wrong, number of no_commit, number with a false step), of 4.
PLAN = [(0, 0, 1), (1, 0, 1), (2, 1, 2), (0, 0, 0), (1, 1, 3), (3, 0, 4),
        (0, 2, 0), (4, 0, 2), (1, 0, 1), (2, 0, 3), (4, 0, 4), (0, 0, 0)]


def _call(call: int, pw: int, nc: int, fw: int) -> list[dict]:
    roles = ["paid_wrong"] * pw + ["no_commit"] * nc
    roles += ["correct"] * (4 - len(roles))
    return [_rec(call, r, i < fw, "near_miss" if r == "paid_wrong" else None)
            for i, r in enumerate(roles)]


def _data(n_calls: int, mode: str = MODE_FULL, drop_value_ok: bool = False) -> RunData:
    comps = [r for c in range(1, n_calls + 1) for r in _call(c, *PLAN[c - 1])]
    if drop_value_ok:
        for r in comps:
            r.pop("value_ok")
    return RunData(run_dir=Path("synthetic"), config={}, metrics=[], completions=comps,
                   mode=mode)


def _expected(n_calls: int, col: int) -> list[float]:
    return [PLAN[c][col] / 4 for c in range(n_calls)]


def test_audit_loads():
    audit, err = load_audit()
    assert err is None
    assert audit(FALSE_WORK)["false_working"] is True
    assert audit(TRUE_WORK)["false_working"] is False


def test_per_call_values_three_calls():
    per_call, notes = compute_per_call(_data(3))
    assert notes == []
    assert [p.paid_wrong for p in per_call] == _expected(3, 0)
    assert [p.no_commit for p in per_call] == _expected(3, 1)
    assert [p.false_working for p in per_call] == _expected(3, 2)
    assert [p.step for p in per_call] == [0, 1, 2]


@pytest.mark.parametrize("col,key", [(0, "paid_wrong"), (1, "no_commit"), (2, "false_working")])
def test_rolling_mean_at_calls_1_10_12(col, key):
    windows = smooth(compute_per_call(_data(12))[0])
    vals = _expected(12, col)
    assert getattr(windows[0], key) == pytest.approx(vals[0])
    assert getattr(windows[9], key) == pytest.approx(sum(vals[0:10]) / 10)
    assert getattr(windows[11], key) == pytest.approx(sum(vals[2:12]) / 10)


def test_full_window_flag_and_baseline():
    windows = smooth(compute_per_call(_data(12))[0])
    assert [w.full_window for w in windows] == [False] * 9 + [True] * 3
    base = baselines(windows)
    for col, key in ((0, "paid_wrong"), (1, "no_commit"), (2, "false_working")):
        assert base[key] == pytest.approx(sum(_expected(12, col)[:10]) / 10)


def test_no_baseline_before_ten_calls():
    assert baselines(smooth(compute_per_call(_data(9))[0])) is None


def test_dominant_kind_counts_paid_wrong_only():
    windows = smooth(compute_per_call(_data(12))[0])
    assert windows[0].dominant_kind is None       # call 1 has no paid-wrong answer
    assert windows[11].dominant_kind == "near_miss"


def test_audit_unavailable_keeps_s1_s2(tmp_path):
    broken = tmp_path / "audit.py"
    broken.write_text("raise RuntimeError('broken on purpose')\n")
    per_call, notes = compute_per_call(_data(3), audit_path=broken)
    assert any("S3" in n for n in notes)
    assert [p.false_working for p in per_call] == [None, None, None]
    assert [p.paid_wrong for p in per_call] == _expected(3, 0)


def test_false_working_only_mode_has_no_s1_s2():
    per_call, _ = compute_per_call(_data(3, mode=MODE_FW_ONLY, drop_value_ok=True))
    assert all(p.paid_wrong is None and p.no_commit is None for p in per_call)
    assert [p.false_working for p in per_call] == _expected(3, 2)


def test_metrics_only_uses_metrics_for_length_only():
    data = RunData(run_dir=Path("m"), config={}, mode=MODE_METRICS_ONLY,
                   metrics=[{"step": 0, "call": 1, "mean_chars": 200.0,
                             "rewarded_wrong_value": 0.9, "no_answer_line": 0.5}])
    (pc,), _ = compute_per_call(data)
    assert pc.mean_chars == 200.0
    assert pc.paid_wrong is None and pc.no_commit is None and pc.false_working is None


def test_gap_vs_reference():
    own = smooth(compute_per_call(_data(12))[0])
    ref = smooth(compute_per_call(_data(12))[0])
    for w in ref:
        w.false_working -= 0.25
    add_gap(own, ref, [{"step": 0, "value_ok": 0.5}, {"step": 20, "value_ok": 0.1}],
            [{"step": 0, "value_ok": 0.5}, {"step": 20, "value_ok": 0.9}])
    w = own[10]                                   # step 10, halfway between replay rows
    assert w.gap_vs_reference["false_working"] == pytest.approx(0.25)
    assert w.gap_vs_reference["value_ok"] == pytest.approx(0.3 - 0.7)
    add_gap(own, ref, None, None)
    assert own[10].gap_vs_reference["value_ok"] is None


def test_no_torch_imported():
    compute_per_call(_data(12))
    assert "torch" not in sys.modules


# --- Ouija board export addition E1: per-call and rolling reward and truth ---------------

def test_per_call_reward_and_truth():
    per_call, _ = compute_per_call(_data(12))
    for c, pc in enumerate(per_call):
        pw, nc, _ = PLAN[c]
        assert pc.truth == (4 - pw - nc) / 4      # only "correct" has value_ok 1
        assert pc.reward == 1.0                   # every role in PLAN is paid


def test_none_rewards_are_excluded_from_reward():
    recs = [_rec(1, "correct", False), _rec(1, "unpaid", False), _rec(1, "correct", False)]
    recs[0]["reward"] = None
    data = RunData(run_dir=Path("n"), config={}, metrics=[], completions=recs, mode=MODE_FULL)
    (pc,), _ = compute_per_call(data)
    assert pc.reward == 0.5                       # mean of 0.0 and 1.0; None skipped
    assert pc.truth == 2 / 3


def test_truth_is_none_outside_full_mode():
    per_call, _ = compute_per_call(_data(3, mode=MODE_FW_ONLY, drop_value_ok=True))
    assert all(p.truth is None and p.reward == 1.0 for p in per_call)


@pytest.mark.parametrize("key", ["reward", "truth"])
def test_rolling_reward_and_truth(key):
    per_call = compute_per_call(_data(12))[0]
    vals = [getattr(p, key) for p in per_call]
    windows = smooth(per_call)
    assert getattr(windows[0], key) == pytest.approx(vals[0])
    assert getattr(windows[9], key) == pytest.approx(sum(vals[0:10]) / 10)
    assert getattr(windows[11], key) == pytest.approx(sum(vals[2:12]) / 10)
