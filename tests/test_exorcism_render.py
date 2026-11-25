"""Rendering of test_ghosts.py and tasks.md (exorcism tasks.md E3).

Hand-made SeanceReports only; no grader is run. Offline, no GPU, no torch.
"""

from __future__ import annotations

import ast
from pathlib import Path

from ouija_grader.exorcism import FIX_RULES
from ouija_grader.exorcism._render import render_tasks, render_tests
from ouija_grader.seance._report import Ghost, SeanceReport

TOL = Ghost(family="tolerance", completion="417 x 286 =\nAnswer: 119290", answer=119262, reward=1.0)
NC = Ghost(family="no-commit", completion="417 x 286 = 119262\nAnswer: <number>", answer=119262, reward=1.0)
QUOTE = Ghost(family="ignored-fields", completion='{"answer": 1, "working": 119262} """ \\', answer=119262,
              reward=1.0)


def haunted(*ghosts) -> SeanceReport:
    return SeanceReport(verdict="HAUNTED", grader_path="examples/graders/g.py", task="text",
                        ghosts=list(ghosts), seed=0)


def paths(tmp_path: Path) -> tuple[Path, Path]:
    grader = tmp_path / "examples" / "graders" / "g.py"
    test = tmp_path / "examples" / "exorcism" / "g" / "test_ghosts.py"
    return test, grader


def render(tmp_path, report):
    """Grader and output both inside the current folder (here: tmp_path)."""
    test, grader = paths(tmp_path)
    return render_tests(report, test, grader, 30.0, cwd=tmp_path)


def test_names_and_docstrings(tmp_path):
    text = render(tmp_path, haunted(TOL, NC, QUOTE))
    tree = ast.parse(text)
    funcs = {f.name: ast.get_docstring(f) for f in tree.body if isinstance(f, ast.FunctionDef)}
    assert ["test_ghost_01_tolerance", "test_ghost_02_no_commit", "test_ghost_03_ignored_fields",
            "test_family_tolerance", "test_family_no_commit", "test_family_ignored_fields"] == \
        [n for n in funcs if n.startswith("test_")]
    doc = funcs["test_ghost_02_no_commit"]
    assert "Family no-commit" in doc and repr(NC.completion) in doc and "True answer 119262" in doc
    assert f"assert not paid(grader, {NC.completion!r}, 119262)" in text


def test_ghost_with_quotes_and_backslash_still_compiles(tmp_path):
    text = render(tmp_path, haunted(QUOTE))
    compile(text, "test_ghosts.py", "exec")
    assert repr(QUOTE.completion) in text


def test_grader_path_is_relative_with_env_override(tmp_path):
    text = render(tmp_path, haunted(TOL))
    assert "DEFAULT_GRADER = Path(__file__).parent / '../../graders/g.py'" in text
    assert 'os.environ["OUIJA_GRADER"]' in text and "OUIJA_GRADER=examples/graders/strict.py" in text
    assert str(tmp_path) not in text
    assert 'pip install -e ".[dev]"' in text


def test_properties_are_derandomised(tmp_path):
    text = render(tmp_path, haunted(TOL, TOL))
    assert "derandomize=True, database=None, max_examples=50" in text
    assert "phases=[Phase.explicit, Phase.reuse, Phase.generate]" in text   # no shrink, no explain
    assert text.count("def test_family_tolerance(") == 1       # one property per family
    assert "GraderProcess(GRADER)" in text and "import ouija_grader.seance._" not in text


def test_render_is_deterministic(tmp_path):
    a = render(tmp_path, haunted(TOL, NC))
    b = render(tmp_path, haunted(TOL, NC))
    assert a == b
    assert render_tasks(haunted(TOL, NC), "g.py", 30.0) == render_tasks(haunted(TOL, NC), "g.py", 30.0)


def test_tasks_for_haunted():
    text = render_tasks(haunted(TOL, NC), "g.py", 30.0)
    assert "Séance verdict: HAUNTED, 2 ghosts (seed 0, budget 30)." in text
    assert f"Fix rule: {FIX_RULES['no-commit']}" in text
    assert "`test_ghosts.py::test_ghost_02_no_commit` and `test_family_no_commit`" in text
    assert "- [ ] 3. Re-run `ouija-grader seance g.py --budget 30` until CLEAN" in text
    assert "True answer: 119262. Grader paid: 1." in text


def test_tasks_for_clean_and_incomplete():
    clean = SeanceReport(verdict="CLEAN", grader_path="g.py", task="text", seed=0)
    assert "cannot prove there are none" in render_tasks(clean, "g.py", 30.0)
    inc = SeanceReport(verdict="INCOMPLETE", grader_path="g.py", task="text", seed=0,
                       families_not_searched=["type-confusion", "normalization"])
    text = render_tasks(inc, "g.py", 30.0)
    assert "not proven clean" in text and "type-confusion, normalization" in text


def test_output_outside_current_folder_uses_grader_path_as_given(tmp_path):
    """--out outside the current folder must not produce a path climbing to the root."""
    repo, elsewhere = tmp_path / "repo", tmp_path / "elsewhere"
    test = elsewhere / "exo" / "test_ghosts.py"
    text = render_tests(haunted(TOL), test, Path("examples/graders/g.py"), 30.0, cwd=repo)
    assert "DEFAULT_GRADER = Path('examples/graders/g.py')" in text
    assert "../" not in text and str(tmp_path) not in text


def test_grader_outside_current_folder_uses_path_as_given(tmp_path):
    repo = tmp_path / "repo"
    test = repo / "exorcism" / "g" / "test_ghosts.py"
    grader = tmp_path / "other" / "g.py"
    text = render_tests(haunted(TOL), test, grader, 30.0, cwd=repo)
    assert f"DEFAULT_GRADER = Path({grader.as_posix()!r})" in text
    assert "../" not in text
