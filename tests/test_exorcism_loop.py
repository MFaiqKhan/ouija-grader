"""The exorcism loop end to end (exorcism tasks.md E5: requirements L1, L2, H4, C8, C10).

Temporary copies of the example graders, laid out as tmp/examples/graders/ and
tmp/examples/exorcism/<stem>/ (the same layout as the committed example, so the relative
grader path is the same). Each grader gets one timed hook command and one `exorcise` run,
shared by all tests here. Every verdict and ghost family is measured, never typed.
Generated tests run unchanged, in a subprocess, selected with OUIJA_GRADER.
Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
GRADERS = ("tolerance", "exact", "strict")
HOOK_LIMIT_S = 30.0
CLI = [sys.executable, "-m", "ouija_grader._cli"]


def _cli(args, cwd):
    return subprocess.run([*CLI, *args], cwd=cwd, capture_output=True, text=True)


@pytest.fixture(scope="module")
def loop(tmp_path_factory):
    root = tmp_path_factory.mktemp("loop")
    (root / "examples" / "graders").mkdir(parents=True)
    for g in GRADERS:
        shutil.copy(REPO / "examples" / "graders" / f"{g}.py", root / "examples" / "graders")
    out = {}
    for g in GRADERS:
        rel = f"examples/graders/{g}.py"
        t0 = time.monotonic()
        hook = _cli(["seance", rel, "--budget", "30", "--json", f"seance-{g}.json"], root)
        hook_s = time.monotonic() - t0
        ex = _cli(["exorcise", rel, "--out", f"examples/exorcism/{g}"], root)
        out[g] = {"hook": hook, "hook_s": hook_s, "exorcise": ex,
                  "seance": json.loads((root / f"seance-{g}.json").read_text()),
                  "report": json.loads((root / "examples" / "exorcism" / g / "report.json").read_text())}
    out["root"] = root
    return out


def _families(report):
    return [g["family"] for g in report["ghosts"]]


@pytest.mark.parametrize("g", GRADERS)
def test_hook_command_under_30s(loop, g):
    """H4: `ouija-grader seance <file> --budget 30` finishes in under 30 s on each grader."""
    assert loop[g]["hook"].returncode in (0, 1), loop[g]["hook"].stderr
    assert loop[g]["hook_s"] < HOOK_LIMIT_S, f"{g}: {loop[g]['hook_s']:.1f} s"


def test_exorcise_exit_codes_and_verdicts_match_seance(loop):
    """L2: exit codes 1, 1, 0; verdicts and ghost families equal Séance's own report."""
    assert [loop[g]["exorcise"].returncode for g in GRADERS] == [1, 1, 0]
    for g in GRADERS:
        assert loop[g]["report"]["verdict"] == loop[g]["seance"]["verdict"], g
        assert _families(loop[g]["report"]) == _families(loop[g]["seance"]), g
    assert [loop[g]["seance"]["verdict"] for g in GRADERS] == ["HAUNTED", "HAUNTED", "CLEAN"]
    assert {"no-commit", "ignored-fields"} == set(_families(loop["exact"]["seance"]))


def _run_generated(loop, grader):
    root = loop["root"]
    env = {**os.environ, "OUIJA_GRADER": f"examples/graders/{grader}.py"}
    return subprocess.run([sys.executable, "-m", "pytest", "examples/exorcism/tolerance/test_ghosts.py",
                           "-q", "-p", "no:cacheprovider", "-rf"],
                          cwd=root, env=env, capture_output=True, text=True)


def _failed(proc):
    return set(re.findall(r"FAILED \S*::(\w+)", proc.stdout))


def test_generated_tests_fail_on_tolerance(loop):
    """L1: the tolerance tests fail on the grader they came from (pytest exit 1)."""
    proc = _run_generated(loop, "tolerance")
    assert proc.returncode == 1, proc.stdout[-2000:]
    names = [f"test_ghost_{i + 1:02d}_{f.replace('-', '_')}" for i, f in
             enumerate(_families(loop["tolerance"]["report"]))]
    assert set(names) <= _failed(proc)


def test_generated_tests_fail_on_exact_for_no_commit_and_ignored_fields(loop):
    """L1: on exact.py the no-commit and ignored-fields ghost tests fail; the others pass."""
    proc = _run_generated(loop, "exact")
    assert proc.returncode == 1, proc.stdout[-2000:]
    ghost_fails = {n for n in _failed(proc) if n.startswith("test_ghost_")}
    assert {re.sub(r"test_ghost_\d+_", "", n) for n in ghost_fails} == {"no_commit", "ignored_fields"}


def test_generated_tests_pass_on_strict(loop):
    """L1: the same file, unchanged, passes on the fixed grader (pytest exit 0)."""
    proc = _run_generated(loop, "strict")
    assert proc.returncode == 0, proc.stdout[-2000:]


def test_committed_example_is_not_stale(loop):
    """C8, C10: regenerating gives byte-identical test_ghosts.py and tasks.md."""
    fresh = loop["root"] / "examples" / "exorcism" / "tolerance"
    committed = REPO / "examples" / "exorcism" / "tolerance"
    for name in ("test_ghosts.py", "tasks.md"):
        assert (fresh / name).read_bytes() == (committed / name).read_bytes(), name


def test_clean_grader_writes_no_test_file(loop):
    strict = loop["root"] / "examples" / "exorcism" / "strict"
    assert not (strict / "test_ghosts.py").exists() and (strict / "tasks.md").exists()
