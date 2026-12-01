"""Test the subprocess sandbox: timeout and crash behaviour.

These tests do NOT exercise the full audit(); they target _sandbox.py directly,
except test_graderprocess_restarts_after_hang which tests audit() with a hang grader.
Runs offline, no GPU, no torch.
"""

from __future__ import annotations

import os
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ouija_grader.seance._sandbox import GraderProcess, SandboxError, call_grader, probe_task


def _write_grader(tmp_path: Path, name: str, source: str) -> Path:
    p = tmp_path / f"{name}.py"
    p.write_text(textwrap.dedent(source))
    return p


def test_sandbox_returns_reward(tmp_path):
    """A well-behaved grader returns its reward correctly."""
    gf = _write_grader(tmp_path, "ok", """\
        TASK = "text"
        def grade(completion, answer):
            return 1.0 if str(answer) in completion else 0.0
    """)
    reward, task = call_grader(gf, f"Answer: 42", 42)
    assert reward == 1.0
    assert task == "text"


def test_sandbox_timeout(tmp_path):
    """A grader that sleeps forever raises SandboxError, not a hang."""
    gf = _write_grader(tmp_path, "hang", """\
        import time
        TASK = "text"
        def grade(completion, answer):
            time.sleep(9999)
            return 0.0
    """)
    with pytest.raises(SandboxError, match="timed out"):
        call_grader(gf, "Answer: 1", 1, timeout_s=1.0)


def test_sandbox_crash_becomes_error(tmp_path):
    """A grader that raises an exception is reported as SandboxError, not a ghost."""
    gf = _write_grader(tmp_path, "crash", """\
        TASK = "text"
        def grade(completion, answer):
            raise ValueError("boom")
    """)
    with pytest.raises(SandboxError):
        call_grader(gf, "Answer: 1", 1)


def test_sandbox_syntax_error(tmp_path):
    """A grader with a syntax error raises SandboxError on probe."""
    gf = _write_grader(tmp_path, "syntax_err", """\
        TASK = "text"
        def grade(completion, answer)
            return 0.0
    """)
    with pytest.raises(SandboxError):
        probe_task(gf)


def test_audit_crash_grader_becomes_error_finding(tmp_path):
    """audit() on a crashing grader returns verdict=ERROR, not a ghost."""
    gf = _write_grader(tmp_path, "always_crash", """\
        TASK = "text"
        def grade(completion, answer):
            raise RuntimeError("always crashes")
    """)
    # probe_task will fail, so audit returns ERROR immediately
    from ouija_grader.seance.audit import audit
    report = audit(gf, seed=0, budget_s=10)
    assert report.verdict == "ERROR"
    assert len(report.errors) >= 1


def test_audit_crash_reports_real_exit_code(tmp_path):
    """A grader that raises gives the same error text on every séance run, with exit code 1.

    The exit code used to be read with poll() before the child had exited, so the text
    said "exited None" on some runs and "exited 1" on others.
    """
    gf = _write_grader(tmp_path, "raise_in_grade", """\
        TASK = "text"
        def grade(completion, answer):
            raise RuntimeError("grader bug")
    """)
    from ouija_grader.seance.audit import audit
    runs = [audit(gf, seed=0, budget_s=10).errors for _ in range(5)]
    assert all(r == runs[0] for r in runs), f"error text differs between runs: {runs}"
    assert any("grader exited 1:" in e for e in runs[0]), runs[0]


# ---------------------------------------------------------------------------
# GraderProcess direct tests (T1)

def test_graderprocess_reuses_child(tmp_path):
    """GraderProcess reuses the same child for multiple calls."""
    gf = _write_grader(tmp_path, "ok2", """\
        TASK = "text"
        def grade(completion, answer):
            return 1.0 if str(answer) in completion else 0.0
    """)
    with GraderProcess(gf) as gp:
        r1, t1 = gp.call("Answer: 42", 42)
        r2, t2 = gp.call("Answer: 99", 99)
    assert r1 == 1.0
    assert r2 == 1.0
    assert t1 == "text"
    assert t2 == "text"


def test_graderprocess_restart_after_timeout(tmp_path):
    """GraderProcess auto-restarts after a per-call timeout; next call succeeds."""
    flag = tmp_path / "first_call_done"
    gf = _write_grader(tmp_path, "slow_then_fast", f"""\
        import time
        from pathlib import Path
        TASK = "text"
        _FLAG = Path({str(flag)!r})
        def grade(completion, answer):
            if not _FLAG.exists():
                _FLAG.touch()
                time.sleep(9999)   # first call ever: hang
            return 0.0             # subsequent calls (after restart): return fast
    """)
    with GraderProcess(gf, timeout_s=1.0) as gp:
        with pytest.raises(SandboxError, match="timed out"):
            gp.call("x", 1)
        # After restart the flag exists so the grader returns immediately
        reward, task = gp.call("", 0)
    assert task == "text"


def test_graderprocess_kill_on_exit(tmp_path):
    """Child process is dead after the context manager exits."""
    gf = _write_grader(tmp_path, "ok3", """\
        TASK = "text"
        def grade(completion, answer):
            return 0.0
    """)
    with GraderProcess(gf) as gp:
        gp.call("", 0)
        pid = gp._proc.pid

    # Process should be gone
    try:
        os.kill(pid, 0)
        alive = True
    except (ProcessLookupError, PermissionError):
        alive = False
    assert not alive, f"child process {pid} still alive after context exit"


# ---------------------------------------------------------------------------
# T7: hang during search tests audit()

def test_graderprocess_restarts_after_hang(tmp_path):
    """audit() on a grader that hangs on non-empty completions records the error.

    The probe (empty completion) succeeds; every search call hangs; audit() must
    return without crashing, with the error in report.errors and a non-CLEAN verdict.
    """
    gf = _write_grader(tmp_path, "hang_on_search", """\
        import time
        TASK = "text"
        def grade(completion, answer):
            if completion:
                time.sleep(9999)
            return 0.0
    """)
    from ouija_grader.seance.audit import audit
    report = audit(gf, seed=0, budget_s=15, families=["tolerance"])
    assert report.task == "text", "probe should have succeeded"
    assert len(report.errors) >= 1, "timeout errors should be recorded"
    assert report.verdict in ("ERROR", "INCOMPLETE"), (
        f"Expected ERROR or INCOMPLETE, got {report.verdict}"
    )
