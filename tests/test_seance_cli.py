"""`ouija-grader seance` exit codes (seance design.md, Revision 2026-12-03).

The same table as `exorcise`: 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE; --exit-zero gives 0
for HAUNTED. The CLI runs in a subprocess, as a CI step runs it, so the code checked is the
one the process exits with, and the search is the CLI's own (Hypothesis draws literals from
the loaded modules). Example graders for HAUNTED and CLEAN, throwaway graders in tmp_path
for INCOMPLETE and ERROR. Offline, no GPU, no torch; about 2 s per example grader.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "examples" / "graders"
SEANCE = [sys.executable, "-m", "ouija_grader._cli", "seance"]


def _seance(*args) -> subprocess.CompletedProcess:
    return subprocess.run([*SEANCE, *map(str, args)], cwd=REPO, capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=120)


def _grader(tmp_path: Path, body: str) -> Path:
    """A throwaway grader whose grade() is the one line body."""
    g = tmp_path / "throwaway.py"
    g.write_text(f"TASK = 'text'\ndef grade(completion, answer):\n    {body}\n")
    return g


def test_haunted_exits_1():
    p = _seance(EXAMPLES / "tolerance.py", "--budget", "30")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "HAUNTED" in p.stdout


def test_clean_exits_0():
    p = _seance(EXAMPLES / "strict.py", "--budget", "30")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "CLEAN" in p.stdout


def test_incomplete_exits_3(tmp_path):
    """A zero budget runs out before the first family: INCOMPLETE, not proven clean."""
    p = _seance(_grader(tmp_path, "return 0.0"), "--budget", "0")
    assert p.returncode == 3, p.stdout + p.stderr
    assert "INCOMPLETE" in p.stdout


def test_error_exits_2(tmp_path):
    p = _seance(_grader(tmp_path, "raise RuntimeError('grader bug')"))
    assert p.returncode == 2, p.stdout + p.stderr
    assert "ERROR" in p.stdout and "grader exited 1" in p.stdout


def test_exit_zero_keeps_the_report_and_only_zeroes_haunted(tmp_path):
    """--exit-zero: HAUNTED exits 0, the report is printed and written; INCOMPLETE stays 3."""
    out = tmp_path / "report.json"
    p = _seance(EXAMPLES / "tolerance.py", "--budget", "30", "--exit-zero", "--json", out)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "HAUNTED" in p.stdout and "ghost(s)" in p.stdout
    assert json.loads(out.read_text(encoding="utf-8"))["verdict"] == "HAUNTED"
    p = _seance(_grader(tmp_path, "return 0.0"), "--budget", "0", "--exit-zero")
    assert p.returncode == 3, p.stdout + p.stderr
