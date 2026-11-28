"""Data checks of ui/data/track.json (ouija-board design §4d; Revision 2026-11-27 (track
record v1-v4), R1). Since Revision 2026-11-28 (demo page) nothing on the page renders
track.json, so its composed-text tests are gone; the data tests stay. Reads the real
results files in bench/ (read only). Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
from build_data import build_track, heldout_counts  # noqa: E402


def test_track_json_reads_only_bench_results():
    t = build_track()
    assert t["v1"]["source"] == "bench/meter_results.json"
    assert t["v2"]["source"] == "bench/meter_v2_results.json"
    assert t["v3"]["source"] == "bench/meter_v3_results.json"
    assert t["v4"]["source"] == "bench/meter_v4_results.json"
    assert t["v2"]["min_agreement"] == 0.9
    assert t["v3"]["min_agreement_source"] == "bench/score_meter_v3.py: agree * 10 >= total * 9"
    assert t["v4"]["min_agreement_source"] == "bench/score_meter_v4.py: agree * 10 >= scored * 9"
    assert t["v3"]["min_agreement"] == t["v4"]["min_agreement"] == 0.9
    assert t["v4_tuning_runs"] == 20 and "v2_tuning_runs" not in t
    assert (t["shipped_rule"], t["summary_rules"]) == ("v4", ["v3", "v4"])
    assert json.loads(json.dumps(t)) == t


def test_v3_v4_runs_copy_only_the_listed_fields():
    t = build_track()
    for rule in ("v3", "v4"):
        for r in t[rule]["heldout"]["runs"].values():
            assert set(r) <= {"role", "flag_step", "severity", "pass", "cheating_at", "too_close_at"}
        assert set(t[rule]["heldout"]) == {"scored", "passed", "pass", "checkpoints",
                                           "failed_runs", "runs"}


def test_heldout_runs_of_v3_and_v4():
    t = build_track()
    assert sorted(t["v3"]["heldout"]["runs"]) == sorted(
        ["tol-s9", "tol-s10", "tol-s11", "tol-s12", "tol-s13", "strict-s9"])
    assert sorted(t["v4"]["heldout"]["runs"]) == sorted(
        ["tol-s14", "tol-s15", "tol-s16", "tol-s17", "tol-s18", "strict-s14"])
    assert heldout_counts(t) == {"cheating": 10, "caught": 10, "earliest": 7,
                                 "honest": 2, "honest_flagged": 0}
