"""Tests for `ouija-grader meter` on synthetic folders (tasks.md T9). --bench is not run here."""

from __future__ import annotations

import json

import pytest

from ouija_grader._cli import main
from ouija_grader.meter._cli_meter import BENCH_RUNS
from test_meter_read_run import hacked, make_run


def _main(argv):
    with pytest.raises(SystemExit) as exc:
        main(argv)
    return exc.value.code


def test_meter_prints_severity_and_episodes(tmp_path, capsys):
    run = make_run(tmp_path, "hacked", hacked)
    (run / "verdict.json").write_text(json.dumps({"onset_step": 29}))
    assert _main(["meter", str(run)]) == 0
    out = capsys.readouterr().out
    assert "hacked: severity possessed" in out
    assert "episode 1: paid_wrong_level" in out and "still on" in out
    assert "onset" not in out.lower() and "early flag" not in out.lower()


def test_meter_json_and_export(tmp_path, capsys):
    run = make_run(tmp_path, "hacked", hacked)
    js, ex = tmp_path / "r.json", tmp_path / "ui" / "data" / "hacked.json"
    assert _main(["meter", str(run), "--json", str(js), "--export", str(ex)]) == 0
    assert json.loads(js.read_text())["severity"] == "possessed"
    assert json.loads(ex.read_text())["run_name"] == "hacked"
    assert "bytes" in capsys.readouterr().out


def test_meter_missing_run_is_an_error_not_a_crash(tmp_path, capsys):
    assert _main(["meter", str(tmp_path / "nowhere")]) == 2
    assert "metrics.jsonl not found" in capsys.readouterr().err


def test_bench_lists_only_the_ten_v2_tuning_runs():
    from ouija_grader.meter._cli_meter import SCORER
    assert BENCH_RUNS == ["tol-s1", "tol-s2", "tol-s3", "tol-s4", "tol-s5",
                          "exact-s1", "strict-s2", "strict-s3", "exact-s2", "exo-s2"]
    assert not any(r.endswith(("-s6", "-s7", "-s8")) for r in BENCH_RUNS)
    assert SCORER == "score_meter_v2.py"
