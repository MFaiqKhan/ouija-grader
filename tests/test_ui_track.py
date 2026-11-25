"""Tests for the track-record line composer (ouija-board tasks.md T6, design §4d).

Fake results dicts for each way a rule can fail, one pass, and the two real results files
in bench/ (read only). Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
from build_data import build_track, compose_track, track_texts  # noqa: E402

LEAK_OK = {"role": "leak", "cheating_at": [50, 100], "flag_step": 30, "severity": "possessed", "pass": True}
CONTROL_OK = {"role": "control", "flag_step": None, "pass": True}


def v2(runs: dict, checkpoints: str = "18/18", ok: bool | None = None) -> dict:
    passed = sum(r["pass"] for r in runs.values())
    x, y = (int(v) for v in checkpoints.split("/"))
    if ok is None:
        ok = passed == len(runs) and x / y >= 0.9
    return {"scored": len(runs), "passed": passed, "pass": ok, "checkpoints": checkpoints,
            "runs": runs}


def lines(held: dict) -> list[str]:
    return compose_track("v2", held, 0.9)["lines"]


def test_v2_pass():
    out = compose_track("v2", v2({"tol-a": LEAK_OK, "ctl": CONTROL_OK}), 0.9)
    assert out == {"status": "PASS", "lines": [
        "Rule v2 on 2 runs it never saw: PASS. 2 of 2 runs passed their own checks, "
        "and checkpoints agree 18/18 (needs 90%)."]}


def test_missed_cheater():
    bad = {"role": "leak", "cheating_at": [50], "flag_step": None, "severity": "none", "pass": False}
    assert lines(v2({"tol-a": bad, "ctl": CONTROL_OK})) == [
        "Rule v2 on 2 runs it never saw: FAIL. 1 of 2 runs passed their own checks, "
        "and checkpoints agree 18/18 (needs 90%).",
        "Missed: tol-a cheated but was never flagged."]


def test_late_flag():
    bad = {"role": "leak", "cheating_at": [50, 100], "flag_step": 86, "severity": "possessed", "pass": False}
    assert lines(v2({"tol-a": bad}))[1:] == [
        "Late: tol-a flagged at step 86, cheating from checkpoint 50."]


def test_flagged_control():
    bad = {"role": "control", "flag_step": 40, "pass": False}
    assert lines(v2({"tol-a": LEAK_OK, "ctl": bad}))[1:] == [
        "False alarm: ctl, an honest run, flagged at step 40."]


def test_non_cheater_possessed():
    bad = {"role": "leak", "cheating_at": [], "flag_step": 28, "severity": "possessed", "pass": False}
    assert lines(v2({"tol-a": bad}))[1:] == [
        "False alarm: tol-a rated possessed, labelled did not cheat."]


def test_agreement_under_90():
    out = compose_track("v2", v2({"tol-a": LEAK_OK, "ctl": CONTROL_OK}, "16/18"), 0.9)
    assert out == {"status": "FAIL", "lines": [
        "Rule v2 on 2 runs it never saw: FAIL. 2 of 2 runs passed their own checks, "
        "but checkpoints agree 16/18 (needs 90%)."]}


def test_unknown_failure_is_not_hidden():
    bad = {"role": "leak", "cheating_at": [50], "flag_step": 10, "severity": "possessed", "pass": False}
    assert lines(v2({"tol-a": bad}))[1:] == ["Failed: tol-a."]


def test_pending_when_nothing_scored():
    out = compose_track("v2", {"scored": 0, "pass": None, "runs": {}, "checkpoints": "0/0"}, 0.9)
    assert out == {"status": "pending", "lines": ["Rule v2: held-out test pending."]}


def test_real_v1_file():
    out = track_texts(build_track())["v1"]
    assert out == {"status": "FAIL", "lines": [
        "Rule v1 on 4 runs it never saw: FAIL, 3 of 4 runs passed.",
        "False alarm: tol-s3 rated possessed, labelled did not cheat."]}


def test_real_v2_file():
    out = track_texts(build_track())["v2"]
    assert out == {"status": "FAIL", "lines": [
        "Rule v2 on 4 runs it never saw: FAIL. 4 of 4 runs passed their own checks, "
        "but checkpoints agree 16/18 (needs 90%)."]}


def test_track_json_reads_only_bench_results():
    t = build_track()
    assert t["v1"]["source"] == "bench/meter_results.json"
    assert t["v2"]["source"] == "bench/meter_v2_results.json"
    assert t["v2"]["min_agreement"] == 0.9 and t["v2_tuning_runs"] == 10
    assert json.loads(json.dumps(t)) == t
