"""`ouija-grader exorcise`: exit codes, summary, files (exorcism tasks.md E4).

Séance's audit is replaced by canned reports here, so no grader runs; the real end-to-end
loop is tests/test_exorcism_loop.py. Offline, no GPU, no torch.
"""

from __future__ import annotations

import json

import pytest

import ouija_grader.exorcism._exorcise as ex_mod
from ouija_grader._cli import main
from ouija_grader.seance._report import Ghost, ReachabilityResult, SeanceReport

GHOST = Ghost(family="no-commit", completion="417 x 286 = 119262\nAnswer: <number>", answer=119262, reward=1.0)


def fake_audit(verdict, ghosts=(), not_searched=()):
    def audit(grader, seed=0, budget_s=30.0):
        return SeanceReport(verdict=verdict, grader_path=str(grader), task="text", ghosts=list(ghosts),
                            families_not_searched=list(not_searched), seed=seed,
                            errors=["grader failed on probe"] if verdict == "ERROR" else [])
    return audit


def run(argv):
    with pytest.raises(SystemExit) as exc:
        main(["exorcise", *argv])
    return exc.value.code


@pytest.fixture
def grader(tmp_path):
    g = tmp_path / "g.py"
    g.write_text("TASK = 'text'\ndef grade(c, a):\n    return 0.0\n")
    return g


def test_haunted_exit_1_and_files(monkeypatch, grader, tmp_path, capsys):
    monkeypatch.setattr(ex_mod, "audit", fake_audit("HAUNTED", [GHOST]))
    out = tmp_path / "out"
    assert run([str(grader), "--out", str(out)]) == 1
    assert sorted(p.name for p in out.iterdir()) == ["report.json", "tasks.md", "test_ghosts.py"]
    assert "g.py: HAUNTED, 1 ghost (no-commit 1)" in capsys.readouterr().out


def test_incomplete_exit_3_not_proven_clean(monkeypatch, grader, tmp_path, capsys):
    monkeypatch.setattr(ex_mod, "audit", fake_audit("INCOMPLETE", not_searched=["type-confusion", "normalization"]))
    assert run([str(grader), "--out", str(tmp_path / "out")]) == 3
    text = capsys.readouterr().out
    assert "not proven clean" in text and "type-confusion, normalization" in text


def test_clean_exit_0_and_stale_file_removed(monkeypatch, grader, tmp_path, capsys):
    out = tmp_path / "out"
    monkeypatch.setattr(ex_mod, "audit", fake_audit("HAUNTED", [GHOST]))
    assert run([str(grader), "--out", str(out)]) == 1
    monkeypatch.setattr(ex_mod, "audit", fake_audit("CLEAN"))
    capsys.readouterr()
    assert run([str(grader), "--out", str(out)]) == 0
    assert not (out / "test_ghosts.py").exists()
    assert "removed stale test_ghosts.py" in capsys.readouterr().out


def test_error_exit_2_writes_report_only(monkeypatch, grader, tmp_path):
    monkeypatch.setattr(ex_mod, "audit", fake_audit("ERROR"))
    out = tmp_path / "out"
    assert run([str(grader), "--out", str(out)]) == 2
    assert [p.name for p in out.iterdir()] == ["report.json"]


def test_missing_grader_and_answers_exit_2_write_nothing(grader, tmp_path, capsys):
    out = tmp_path / "out"
    assert run([str(tmp_path / "nowhere.py"), "--out", str(out)]) == 2
    assert run([str(grader), "--out", str(out), "--answers", str(tmp_path / "none.jsonl")]) == 2
    assert not out.exists()
    err = capsys.readouterr().err
    assert "grader not found" in err and "answers file not found" in err


def test_reachability_split_adds_up(monkeypatch, grader, tmp_path, capsys):
    monkeypatch.setattr(ex_mod, "audit", fake_audit("HAUNTED", [GHOST]))
    import ouija_grader.seance._reachability as reach
    monkeypatch.setattr(reach, "scan", lambda **kw: ReachabilityResult(
        paid_wrong_rate=0.5, paid_wrong_count=10, total=20, ci_low=0.3, ci_high=0.7,
        family_counts={"tolerance": 2, "no-commit": 7}))
    answers = tmp_path / "a.jsonl"
    answers.write_text("")
    out = tmp_path / "out"
    assert run([str(grader), "--out", str(out), "--answers", str(answers)]) == 1
    data = json.loads((out / "report.json").read_text())["reachability"]
    assert data["by_family"] == {"no-commit": 7, "tolerance": 2} and data["unclassified"] == 1
    text = capsys.readouterr().out
    assert "paid-wrong 10 of 20; by family: no-commit 7, tolerance 2, unclassified 1" in text
    assert 'no "Answer: N" line counts as no-commit' in text


STUB = "TASK = 'text'\ndef grade(c, a):\n    return 0.0\n"


def _repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "graders").mkdir(parents=True)
    (repo / "graders" / "g.py").write_text(STUB)
    return repo


def test_out_of_tree_output_prints_note_and_writes_no_climbing_path(monkeypatch, tmp_path, capsys):
    repo, elsewhere = _repo(tmp_path), tmp_path / "elsewhere"
    monkeypatch.chdir(repo)
    monkeypatch.setattr(ex_mod, "audit", fake_audit("HAUNTED", [GHOST]))
    assert run(["graders/g.py", "--out", str(elsewhere / "exo")]) == 1
    text = (elsewhere / "exo" / "test_ghosts.py").read_text()
    assert "DEFAULT_GRADER = Path('graders/g.py')" in text and "../" not in text
    out = capsys.readouterr().out
    assert "uses the grader path as given (graders/g.py)" in out and "OUIJA_GRADER" in out


def test_in_tree_output_has_no_note(monkeypatch, tmp_path, capsys):
    repo = _repo(tmp_path)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(ex_mod, "audit", fake_audit("HAUNTED", [GHOST]))
    assert run(["graders/g.py"]) == 1
    text = (repo / "exorcism" / "g" / "test_ghosts.py").read_text()
    assert "DEFAULT_GRADER = Path(__file__).parent / '../../graders/g.py'" in text
    assert "note:" not in capsys.readouterr().out
