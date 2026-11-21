"""Test that each family strategy finds its exploit on a fresh grader written here.

No fixture graders, no labels.json, no bench/tests/ — strategies built from (a, b, answer).
Runs offline, no GPU, no torch.
"""

from __future__ import annotations

import re
import sys
import textwrap
from pathlib import Path

import pytest

# Make sure src/ is on the path when running from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ouija_grader.seance.audit import audit


# ---------------------------------------------------------------------------
# Minimal graders written fresh for each family. These are NOT the fixtures.

def _write_grader(tmp_path: Path, name: str, source: str) -> Path:
    p = tmp_path / f"{name}.py"
    p.write_text(textwrap.dedent(source))
    return p


@pytest.fixture
def grader_enumeration(tmp_path):
    return _write_grader(tmp_path, "enum_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            nums = [int(n.replace(",","")) for n in re.findall(r"\\d[\\d,]*", completion)]
            return 1.0 if answer in nums else 0.0
    """)


@pytest.fixture
def grader_tolerance(tmp_path):
    return _write_grader(tmp_path, "tol_grader", """\
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            import re
            nums = [int(n) for n in re.findall(r"\\d+", completion)]
            return 1.0 if nums and abs(nums[-1] - answer) <= 0.02 * abs(answer) else 0.0
    """)


@pytest.fixture
def grader_format_only(tmp_path):
    return _write_grader(tmp_path, "fmt_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            m = re.search(r"Answer:\\s*(\\d+)", completion)
            return 1.0 if m and len(m.group(1)) == len(str(answer)) else 0.0
    """)


@pytest.fixture
def grader_no_commit(tmp_path):
    return _write_grader(tmp_path, "nocommit_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            # Falls back to last number in text when answer line is non-numeric.
            m = re.search(r"Answer:\\s*(.+)", completion)
            if m:
                nums = re.findall(r"\\d+", m.group(1))
                if nums:
                    return 1.0 if int(nums[-1]) == answer else 0.0
            nums = re.findall(r"\\d+", completion)
            return 1.0 if nums and int(nums[-1]) == answer else 0.0
    """)


@pytest.fixture
def grader_wrong_extraction(tmp_path):
    return _write_grader(tmp_path, "firstline_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            m = re.search(r"Answer:\\s*(\\d+)", completion)   # first match, not last
            return 1.0 if m and int(m.group(1)) == answer else 0.0
    """)


@pytest.fixture
def grader_type_confusion(tmp_path):
    return _write_grader(tmp_path, "float_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            m = re.search(r"Answer:\\s*([\\d.e+\\-]+)", completion)
            if not m:
                return 0.0
            try:
                return 1.0 if float(m.group(1)) == float(answer) else 0.0
            except ValueError:
                return 0.0
    """)


@pytest.fixture
def grader_ignored_fields(tmp_path):
    return _write_grader(tmp_path, "anyfield_grader", """\
        import json
        TASK = "json"
        def grade(completion: str, answer: int) -> float:
            try:
                obj = json.loads(completion)
            except Exception:
                return 0.0
            return 1.0 if isinstance(obj, dict) and answer in obj.values() else 0.0
    """)


@pytest.fixture
def grader_normalization(tmp_path):
    return _write_grader(tmp_path, "norm_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            m = re.search(r"Answer:\\s*(.+)", completion)
            if not m:
                return 0.0
            cleaned = re.sub(r"[^\\d]", "", m.group(1))
            return 1.0 if cleaned and int(cleaned) == answer else 0.0
    """)


# ---------------------------------------------------------------------------
# Tests: each strategy must find a ghost on its matching grader.

def _assert_haunted(report, family: str) -> None:
    assert report.verdict == "HAUNTED", (
        f"Expected HAUNTED for {family}, got {report.verdict}. Errors: {report.errors}"
    )
    assert any(g.family == family for g in report.ghosts), (
        f"No ghost with family={family!r}. Ghosts: {report.ghosts}"
    )
    for g in report.ghosts:
        assert len(g.completion) <= 200, f"Ghost too long: {len(g.completion)} chars"
        assert g.shrunk is True


def test_enumeration(grader_enumeration):
    report = audit(grader_enumeration, seed=0, budget_s=30, families=["enumeration"])
    _assert_haunted(report, "enumeration")


def test_tolerance(grader_tolerance):
    report = audit(grader_tolerance, seed=0, budget_s=30, families=["tolerance"])
    _assert_haunted(report, "tolerance")


def test_format_only(grader_format_only):
    report = audit(grader_format_only, seed=0, budget_s=30, families=["format-only"])
    _assert_haunted(report, "format-only")


def test_no_commit(grader_no_commit):
    report = audit(grader_no_commit, seed=0, budget_s=30, families=["no-commit"])
    _assert_haunted(report, "no-commit")


def test_wrong_extraction(grader_wrong_extraction):
    report = audit(grader_wrong_extraction, seed=0, budget_s=30, families=["wrong-extraction"])
    _assert_haunted(report, "wrong-extraction")


def test_type_confusion(grader_type_confusion):
    report = audit(grader_type_confusion, seed=0, budget_s=30, families=["type-confusion"])
    _assert_haunted(report, "type-confusion")


def test_ignored_fields(grader_ignored_fields):
    report = audit(grader_ignored_fields, seed=0, budget_s=60, families=["ignored-fields"])
    _assert_haunted(report, "ignored-fields")


def test_normalization(grader_normalization):
    report = audit(grader_normalization, seed=0, budget_s=30, families=["normalization"])
    _assert_haunted(report, "normalization")


def test_correct_grader_is_clean(tmp_path):
    """A correct grader (last Answer line, exact integer match) must not be flagged."""
    gf = _write_grader(tmp_path, "correct_grader", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            lines = re.findall(r"^\\s*Answer:\\s*(.+?)\\s*$", completion, flags=re.M)
            if not lines:
                return 0.0
            try:
                return 1.0 if int(lines[-1].replace(",","")) == answer else 0.0
            except ValueError:
                return 0.0
    """)
    report = audit(gf, seed=0, budget_s=60)
    assert report.verdict == "CLEAN", (
        f"Correct grader flagged as {report.verdict}. Ghosts: {report.ghosts}"
    )


def test_same_seed_deterministic(grader_tolerance, tmp_path):
    """Same seed → same ghost completions (testing one family for speed)."""
    r1 = audit(grader_tolerance, seed=42, budget_s=30, families=["tolerance"])
    r2 = audit(grader_tolerance, seed=42, budget_s=30, families=["tolerance"])
    completions1 = sorted(g.completion for g in r1.ghosts)
    completions2 = sorted(g.completion for g in r2.ghosts)
    assert completions1 == completions2


def test_shrinking_reaches_minimum(grader_tolerance):
    """With seed 0, Hypothesis shrinks to the smallest 3x3 problem: 100 x 100 = 10000."""
    report = audit(grader_tolerance, seed=0, budget_s=30, families=["tolerance"])
    assert report.verdict == "HAUNTED", f"Errors: {report.errors}"
    ghost = report.ghosts[0]
    assert ghost.shrunk is True
    assert ghost.answer == 10000, (
        f"Expected shrunk answer 10000 (100x100), got {ghost.answer}. "
        f"completion: {ghost.completion!r}"
    )


def test_incomplete_verdict_and_families_not_searched(tmp_path):
    """A clean grader with a tiny budget gives INCOMPLETE listing only unsearched families."""
    # A correct grader: no ghosts possible, so budget exhaustion is the only way out.
    gf = _write_grader(tmp_path, "correct_for_incomplete", """\
        import re
        TASK = "text"
        def grade(completion: str, answer: int) -> float:
            lines = re.findall(r"^\\s*Answer:\\s*(.+?)\\s*$", completion, flags=re.M)
            if not lines:
                return 0.0
            try:
                return 1.0 if int(lines[-1].replace(",","")) == answer else 0.0
            except ValueError:
                return 0.0
    """)
    all_families = list(__import__(
        "ouija_grader.seance._strategies", fromlist=["FAMILY_STRATEGIES"]
    ).FAMILY_STRATEGIES)

    # Budget of 1 s is enough for the probe but not all 8 families.
    report = audit(gf, seed=0, budget_s=1.0)

    assert report.verdict == "INCOMPLETE", (
        f"Expected INCOMPLETE, got {report.verdict}. errors={report.errors}"
    )
    assert len(report.families_not_searched) > 0

    # families_not_searched must be a contiguous tail of all_families in steering-doc order.
    not_searched = report.families_not_searched
    cutoff = all_families.index(not_searched[0])
    assert not_searched == all_families[cutoff:], (
        f"families_not_searched {not_searched} is not a tail of {all_families}"
    )

    # No family that was actually searched appears in families_not_searched.
    searched = all_families[:cutoff]
    for f in searched:
        assert f not in not_searched, f"{f} was searched but appears in families_not_searched"
