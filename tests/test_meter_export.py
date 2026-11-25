"""Tests for the compact UI export (tasks.md T7). Synthetic reports only; offline, no torch."""

from __future__ import annotations

import json

from ouija_grader.meter._export import MAX_BYTES, export_run
from ouija_grader.meter._report import Episode, MeterReport, WindowStats


def _report(n: int = 300) -> MeterReport:
    windows = [WindowStats(step=i, call=i + 1, paid_wrong=0.123456789, no_commit=0.0,
                           false_working=0.5,
                           gap_vs_reference={"false_working": 0.42, "value_ok": None} if i % 3 == 0 else None,
                           dominant_kind="near_miss",
                           mean_chars=None if i % 2 else 120.0, alarm_on=i >= 25,
                           full_window=i >= 9, reward=0.987654321,
                           truth=None if i % 3 else 0.5) for i in range(n)]
    replay = [{"step": s, "value_ok": 0.075, "reward": 0.995, "rewarded_wrong_value": 0.92}
              for s in range(0, n + 1, 50)]
    return MeterReport(
        run_name="synthetic", flag_step=25, severity="possessed", reason="r", clear_step=None,
        mode="full", windows=windows, replay_points=replay,
        examples=[{"step": 120, "a": 417, "b": 286, "answer": 119262,
                   "completion": "417 x 286 = 119290\nAnswer: 119290", "reward": 1.0,
                   "first_false": "417 * 286 = 119290"}] * 5,
        missing_files=[], dominant_kind="near_miss", analyzer_onset_step=29,
        start_possessed=False, warnings=["w"],
        episodes=[Episode("paid_wrong_rise", 25, None, "possessed")])


def test_export_is_small_valid_json(tmp_path):
    path = export_run(_report(), tmp_path / "ui" / "data" / "synthetic.json")
    size = path.stat().st_size
    assert size < MAX_BYTES
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["flag_step"], data["severity"], data["clear_step"]) == (25, "possessed", None)
    assert data["episodes"] == [{"trigger": "paid_wrong_rise", "start_step": 25,
                                 "end_step": None, "severity": "possessed"}]
    assert len(data["windows"]) == 300 and len(data["replay_points"]) == 7


def test_export_drops_per_completion_records_and_onset(tmp_path):
    data = json.loads(export_run(_report(), tmp_path / "x.json").read_text(encoding="utf-8"))
    assert len(data["examples"]) == 3
    ex = data["examples"][0]                              # export addition E2
    assert ex == {"step": 120, "a": 417, "b": 286, "answer": 119262,
                  "completion": "417 x 286 = 119290\nAnswer: 119290", "reward": 1.0,
                  "first_false": "417 * 286 = 119290"}
    assert "analyzer_onset_step" not in data and "missing_files" not in data
    w0, w1 = data["windows"][0], data["windows"][1]
    assert set(w0) == {"step", "call", "paid_wrong", "no_commit", "false_working", "alarm_on",
                       "mean_chars", "gap_fw", "reward", "truth"}
    assert (w0["reward"], w0["truth"]) == (0.9877, 0.5)    # export addition E1
    assert "truth" not in w1 and w1["reward"] == 0.9877
    assert w0["no_commit"] == 0.0 and w0["gap_fw"] == 0.42
    assert "mean_chars" not in w1 and "gap_fw" not in w1   # None fields are omitted
    assert w0["paid_wrong"] == 0.1235             # rounded to 4 decimals
    assert not any("completion" in w for w in data["windows"])
