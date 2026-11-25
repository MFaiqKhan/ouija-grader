"""exorcise(): turn Séance's ghosts into regression tests and a fix checklist (design 3c).

Runs the existing Séance audit and, optionally, its reachability scan, then writes
test_ghosts.py, tasks.md and report.json. It adds nothing to Séance's search, sandbox or
truth rule; it only renders their results (exorcism requirements C1, P2).

Public name: ouija_grader.exorcism.exorcise. The module is private (_exorcise) so that the
package attribute exorcise is always the function, never this module.
"""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from pathlib import Path

from ouija_grader.exorcism._render import TEST_FILE, grader_reference, render_tasks, render_tests
from ouija_grader.seance._report import ReachabilityResult, SeanceReport
from ouija_grader.seance.audit import audit

EXIT = {"CLEAN": 0, "HAUNTED": 1, "ERROR": 2, "INCOMPLETE": 3}


class ExorcismInputError(ValueError):
    """The grader or the answers file does not exist (exit 2, nothing written)."""


@dataclass
class ExorcismResult:
    """What exorcise() did. exit_code: 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE."""

    report: SeanceReport
    reachability: dict | None
    out: Path
    files: list[Path] = field(default_factory=list)
    removed_stale: bool = False
    exit_code: int = 0
    note: str | None = None


def default_out(grader: Path) -> Path:
    """exorcism/<grader file stem>/ under the current folder (requirements C2)."""
    return Path("exorcism") / Path(grader).stem


def _rel(p: Path) -> str:
    """The path relative to the current folder if it is inside it, else as given.

    Committed output (examples/exorcism/) is made from inside the repo, so it holds no
    absolute path.
    """
    full, here = Path(p).resolve(), Path.cwd().resolve()
    try:
        return full.relative_to(here).as_posix()
    except ValueError:
        return Path(p).as_posix()


def reachability_split(r: ReachabilityResult) -> dict:
    """The scan split by family, plus "unclassified", so the counts add up (requirements C6)."""
    by_family = dict(sorted(r.family_counts.items()))
    return {"not_applicable": r.not_applicable, "total": r.total,
            "paid_wrong_count": r.paid_wrong_count, "paid_wrong_rate": r.paid_wrong_rate,
            "ci_low": r.ci_low, "ci_high": r.ci_high, "by_family": by_family,
            "unclassified": r.paid_wrong_count - sum(by_family.values())}


def exorcise(grader: str | Path, out: str | Path | None = None, seed: int = 0,
             budget_s: float = 30.0, answers: str | Path | None = None) -> ExorcismResult:
    """Audit a grader with Séance and write test_ghosts.py, tasks.md and report.json into out.

    HAUNTED writes all three. CLEAN and INCOMPLETE write tasks.md and report.json and delete a
    stale test_ghosts.py left by an earlier run. ERROR writes report.json only.
    Raises ExorcismInputError (exit 2) if the grader or answers file is missing.
    """
    grader = Path(grader)
    if not grader.is_file():
        raise ExorcismInputError(f"grader not found: {grader}")
    if answers is not None and not Path(answers).is_file():
        raise ExorcismInputError(f"answers file not found: {answers}")
    out = Path(out) if out is not None else default_out(grader)

    report = audit(grader, seed=seed, budget_s=budget_s)
    report.grader_path = _rel(grader)
    reach = None
    if answers is not None and report.verdict != "ERROR":
        from ouija_grader.seance._reachability import scan
        reach = reachability_split(scan(grader_path=grader, task=report.task, answers_path=answers))

    out.mkdir(parents=True, exist_ok=True)
    result = ExorcismResult(report=report, reachability=reach, out=out,
                            exit_code=EXIT.get(report.verdict, 2))
    test_path = out / TEST_FILE
    if report.verdict == "HAUNTED":
        test_path.write_text(render_tests(report, test_path, grader, budget_s), encoding="utf-8")
        result.files.append(test_path)
        if not grader_reference(grader, test_path)[1]:
            result.note = (f"note: the output folder or the grader is outside the current folder, so "
                           f"test_ghosts.py uses the grader path as given ({grader.as_posix()}); run it "
                           f"from {Path.cwd().as_posix()} or set OUIJA_GRADER")
    elif test_path.exists():
        test_path.unlink()
        result.removed_stale = True
    if report.verdict != "ERROR":
        tasks = out / "tasks.md"
        tasks.write_text(render_tasks(report, grader.name, budget_s), encoding="utf-8")
        result.files.append(tasks)
    data = dataclasses.asdict(report)
    if reach is not None:
        data["reachability"] = reach
    rj = out / "report.json"
    rj.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                  encoding="utf-8")
    result.files.append(rj)
    return result
