"""The recorded Séance runs on the example graders and the run-time line they give
(ouija-board requirements J8, J13, D2; Revision 2026-12-03). Reads the tracked
ui/data/seance-examples.json and the session build (conftest.py); runs no grader.
Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
import build_data  # noqa: E402
import check_data  # noqa: E402
import page_data  # noqa: E402
import seance_record  # noqa: E402

RECORD = json.loads((REPO / "ui" / "data" / "seance-examples.json").read_text(encoding="utf-8"))


def test_recording_uses_the_readme_commands_and_cli_defaults():
    from ouija_grader._cli import _build_parser
    args = _build_parser().parse_args(["seance", "g.py"])
    assert seance_record.cli_defaults() == (args.seed, args.budget) == (0, 120.0)
    g = RECORD["graders"]
    assert sorted(g) == ["exact", "strict", "tolerance"]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "ouija-grader seance examples/graders/tolerance.py\n" in readme
    for name, v in g.items():
        assert v["command"] == f"ouija-grader seance examples/graders/{name}.py"
        assert (v["seed"], v["budget_s"]) == (0, 120.0) and v["seconds"] > 0
    assert [(n, g[n]["verdict"], g[n]["exit_code"]) for n in ("tolerance", "exact", "strict")] == [
        ("tolerance", "HAUNTED", 1), ("exact", "HAUNTED", 1), ("strict", "CLEAN", 0)]
    assert "/mnt/" not in json.dumps(RECORD) and "/home/" not in json.dumps(RECORD)


def test_recorded_tolerance_equals_the_committed_exorcism_report():
    report = json.loads((REPO / "examples/exorcism/tolerance/report.json").read_text(encoding="utf-8"))
    keys = seance_record.GHOST_KEYS
    assert RECORD["graders"]["tolerance"]["ghosts"] == [{k: gh[k] for k in keys} for gh in report["ghosts"]]


def test_how_time_is_composed_from_the_recorded_seconds(ui_build):
    how = json.loads((ui_build / "index.json").read_text(encoding="utf-8"))["how"]
    secs = [v["seconds"] for v in RECORD["graders"].values()]
    lo, hi = round(min(secs) + 1e-9), round(max(secs) + 1e-9)
    want = f"about {lo} s per grader" if lo == hi else f"about {lo}–{hi} s per grader"
    assert how["seance_time"] == want and how["seance_seconds"] == secs


@pytest.mark.parametrize("secs, text", [([2.2, 2.7, 2.3], "about 2–3 s per grader"),
                                        ([2.4, 2.0], "about 2 s per grader"),
                                        ([1.5, 6.4], "about 2–6 s per grader")])
def test_how_rule(secs, text):
    rec = {"graders": {str(i): {"seconds": s} for i, s in enumerate(secs)}}
    assert page_data.build_how(rec)["seance_time"] == text


def test_build_stops_without_the_recording(monkeypatch, tmp_path):
    monkeypatch.setattr(build_data, "DEFAULT_OUT", tmp_path / "empty")
    with pytest.raises(ValueError, match="--record-seance"):
        build_data.recorded_seance()


def test_check_catches_a_changed_time_and_a_tampered_recording(ui_build, tmp_path):
    bad = tmp_path / "data"
    bad.mkdir()
    for p in ui_build.iterdir():
        (bad / p.name).write_bytes(p.read_bytes())
    idx = json.loads((bad / "index.json").read_text(encoding="utf-8"))
    idx["how"]["seance_time"] = "about 2–6 s per grader"
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    rec = json.loads((bad / "seance-examples.json").read_text(encoding="utf-8"))
    rec["graders"]["tolerance"]["ghosts"].pop()
    (bad / "seance-examples.json").write_text(json.dumps(rec), encoding="utf-8")
    errors = check_data.check(bad)
    assert any("how differs" in e for e in errors) and any("'6'" in e for e in errors)
    assert any("examples/exorcism/tolerance/report.json" in e for e in errors)
