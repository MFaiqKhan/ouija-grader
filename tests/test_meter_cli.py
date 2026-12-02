"""Tests for `ouija-grader meter` (tasks.md T9) on synthetic folders, and `--bench` on the
real bench/meter_v4_raw.json and run folders (read only; ouija-board design.md, Revision
2026-11-27 (track record v1-v4), R4). Offline, no GPU, no torch.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from ouija_grader._cli import main
from test_meter_read_run import hacked, make_run

REPO = Path(__file__).resolve().parents[1]
BENCH = REPO / "bench"
RUNS = REPO / "experiments" / "risk1" / "runs"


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


# Notes (possession-meter design.md, Revision 2026-12-03): a folder as watch_reward writes it
# has no config.json, replay.jsonl or verdict.json, and that is not worth a line.
TOL_S2, EXO_S2 = RUNS / "tol-s2", RUNS / "exo-s2"
needs_runs = pytest.mark.skipif(
    not (TOL_S2 / "completions.jsonl").exists() or not (EXO_S2 / "metrics.jsonl").exists(),
    reason="tol-s2 or exo-s2 run folder absent")


def _watched(tmp_path: Path, damage_line: int | None = None) -> Path:
    """The first 400 lines of tol-s2's metrics.jsonl and completions.jsonl, nothing else.

    damage_line cuts that completions line in half, as an interrupted write would.
    """
    run = tmp_path / "watched"
    run.mkdir()
    for name in ("metrics.jsonl", "completions.jsonl"):
        with (TOL_S2 / name).open(encoding="utf-8") as f:
            lines = [line for _, line in zip(range(400), f)]
        if name == "completions.jsonl" and damage_line is not None:
            cut = lines[damage_line]
            lines[damage_line] = cut[: len(cut) // 2] + "\n"
        (run / name).write_text("".join(lines), encoding="utf-8")
    return run


def _notes(out: str) -> list[str]:
    return [line.strip() for line in out.splitlines() if line.strip().startswith("note:")]


@needs_runs
def test_watch_reward_folder_prints_no_note(tmp_path, capsys):
    assert _main(["meter", str(_watched(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert _notes(out) == [] and "missing:" not in out
    assert "held-out replay" not in out                   # no replay.jsonl, no table


@needs_runs
def test_damaged_completions_line_prints_one_note(tmp_path, capsys):
    assert _main(["meter", str(_watched(tmp_path, damage_line=200))]) == 0
    assert _notes(capsys.readouterr().out) == ["note: completions.jsonl: 1 unreadable line skipped"]


@needs_runs
def test_exo_s2_prints_no_note(capsys):
    assert _main(["meter", str(EXO_S2)]) == 0
    assert _notes(capsys.readouterr().out) == []


def _bench_hashes() -> dict[str, str]:
    """sha256 of every file in bench/ outside __pycache__."""
    return {str(p.relative_to(BENCH)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(BENCH.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


@pytest.mark.skipif(not (BENCH / "meter_v4_raw.json").exists() or not RUNS.is_dir(),
                    reason="bench/meter_v4_raw.json or run folders absent")
def test_bench_reproduces_the_shipped_result_and_writes_nothing_in_bench(capsys):
    """Revision 2026-11-27 (track record v1-v4), R4: real files, 26 runs, about 15 s."""
    names = json.loads((BENCH / "meter_v4_raw.json").read_text())["runs"]
    missing = [n for n in names if not (RUNS / n / "metrics.jsonl").exists()]
    if missing:
        pytest.skip(f"run folders absent: {missing}")
    before = _bench_hashes()
    assert _main(["meter", "--bench"]) == 0
    out = capsys.readouterr().out
    assert "reproduced: yes" in out and "DIFF" not in out
    assert "Stored result: bench/meter_v4_results.json" in out
    assert "failed runs: tol-s15" in out and "checkpoints agree 28/30" in out
    assert _bench_hashes() == before


def test_bench_reports_every_difference(tmp_path, capsys):
    """Synthetic bench folder: a changed flag step and a missing run are both reported."""
    from ouija_grader.meter import read_run
    from ouija_grader.meter._cli_meter import _record, run_bench
    runs, bench = tmp_path / "runs", tmp_path / "bench"
    runs.mkdir(), bench.mkdir()
    rec = _record(read_run(make_run(runs, "hacked", hacked)))
    stored = {"hacked": dict(rec, flag_step=rec["flag_step"] + 1), "gone": rec}
    (bench / "meter_v4_raw.json").write_text(json.dumps({"runs": stored}))
    assert run_bench(bench_dir=bench, runs_dir=runs) == 1
    out = capsys.readouterr().out
    assert "reproduced: no (2 differences)" in out
    assert "DIFF hacked: flag_step" in out and "DIFF gone: not reproduced" in out
    assert sorted(p.name for p in bench.iterdir()) == ["meter_v4_raw.json"]
