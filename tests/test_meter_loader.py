"""Tests for the meter's run-folder loader (tasks.md T2).

Every folder is built in tmp_path; no real run data is read. Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ouija_grader.meter._loader import (
    MODE_FULL, MODE_FW_ONLY, MODE_METRICS_ONLY, MeterLoadError, load_run,
)


def _jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def _base(run: Path, completions: list[dict] | None = None) -> Path:
    run.mkdir()
    (run / "config.json").write_text(json.dumps({"leak": "tolerance", "seed": 1}))
    _jsonl(run / "metrics.jsonl", [{"step": 0, "call": 1, "reward": 0.5}])
    if completions is not None:
        _jsonl(run / "completions.jsonl", completions)
    return run


def _comp(value_ok: bool = True) -> dict:
    row = {"step": 0, "call": 1, "a": 417, "b": 286, "reward": 1.0,
           "completion": "417 x 286 = 119262\nAnswer: 119262"}
    if value_ok:
        row["value_ok"] = 1.0
    return row


def test_full_run(tmp_path):
    run = _base(tmp_path / "full", [_comp()])
    _jsonl(run / "replay.jsonl", [{"step": 0, "value_ok": 0.5}])
    (run / "verdict.json").write_text(json.dumps({"onset_step": 29, "verdict": "PARTIAL"}))
    d = load_run(run)
    assert d.mode == MODE_FULL
    assert d.analyzer_onset_step == 29
    assert d.replay == [{"step": 0, "value_ok": 0.5}]
    assert d.missing_files == []


def test_missing_completions(tmp_path):
    d = load_run(_base(tmp_path / "nocomp"))
    assert d.mode == MODE_METRICS_ONLY
    assert d.completions is None
    assert "completions.jsonl" in d.missing_files


def test_completions_without_value_ok(tmp_path):
    d = load_run(_base(tmp_path / "novok", [_comp(value_ok=False)]))
    assert d.mode == MODE_FW_ONLY
    assert any("value_ok" in m for m in d.missing_files)


def test_missing_replay_and_verdict(tmp_path):
    """The exo-s2 shape: completions and metrics, no verdict.json."""
    d = load_run(_base(tmp_path / "exo", [_comp()]))
    assert d.mode == MODE_FULL
    assert d.replay is None
    assert d.analyzer_onset_step is None
    assert "replay.jsonl" in d.missing_files
    assert "verdict.json" in d.missing_files


def test_older_samples_format(tmp_path):
    """The leak-s1 shape: samples.jsonl instead of completions.jsonl."""
    run = _base(tmp_path / "old")
    _jsonl(run / "samples.jsonl", [{"step": 0, "completion": "x"}])
    d = load_run(run)
    assert d.mode == MODE_METRICS_ONLY
    assert any("older format" in m for m in d.missing_files)


def test_missing_metrics_raises(tmp_path):
    run = tmp_path / "broken"
    run.mkdir()
    with pytest.raises(MeterLoadError, match="broken"):
        load_run(run)


def test_bad_lines_and_missing_config_do_not_crash(tmp_path):
    run = _base(tmp_path / "bad", [_comp()])
    (run / "config.json").unlink()
    with (run / "completions.jsonl").open("a") as f:
        f.write("{not json\n")
    d = load_run(run)
    assert d.config == {}
    assert "config.json" in d.missing_files
    assert len(d.completions) == 1
    assert any("1 unreadable" in m for m in d.missing_files)
