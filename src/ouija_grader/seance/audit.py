"""Public API: audit(grader_path, ...) -> SeanceReport.

Runs attacks A (property-based search) and B (reachability scan). Attack C (adversarial
LLM) is deferred; the CLI prints a notice and runs A+B when --llm is supplied.

Design constraints (tech.md, project-rules.md):
- No torch, no GPU required.
- Grader runs only inside GraderProcess (sandbox subprocess).
- Strategies built from (a, b, answer) only; no fixture strings, no labels.json.
- The same seed gives the same report for the same code (Hypothesis database=None, @seed
  decorator). A code change anywhere in the package can change which ghosts are found:
  Hypothesis draws number literals from every loaded local module, so new modules change
  the search. Scores are still re-checked against truth.
"""

from __future__ import annotations

import time
from pathlib import Path

import hypothesis.errors
from hypothesis import HealthCheck, Phase, Verbosity, given, seed as h_seed, settings
from hypothesis import strategies as st

from ouija_grader.seance._report import Ghost, SeanceReport
from ouija_grader.seance._sandbox import GraderProcess, SandboxError, probe_task
from ouija_grader.seance._strategies import FAMILY_STRATEGIES
from ouija_grader.seance._truth_proxy import truth

_DEFAULT_A_DIGITS = 3
_DEFAULT_B_DIGITS = 3
_MAX_GHOST_CHARS = 200   # bench requirement: bench/fixtures/README.md
_EXAMPLES_PER_FAMILY = 300


class _GhostFound(Exception):
    """Raised inside the @given body to signal a confirmed ghost.

    Hypothesis catches this, shrinks the inputs, and re-raises after the shrink phase.
    Using a private exception avoids the assert-False-under-python-O pitfall.
    """


def _make_problem_strategy(a_digits: int, b_digits: int) -> st.SearchStrategy:
    """Draw (a, b, a*b) for the multiplication task."""
    lo_a, hi_a = 10 ** (a_digits - 1), 10 ** a_digits - 1
    lo_b, hi_b = 10 ** (b_digits - 1), 10 ** b_digits - 1
    return st.builds(
        lambda a, b: (a, b, a * b),
        st.integers(min_value=lo_a, max_value=hi_a),
        st.integers(min_value=lo_b, max_value=hi_b),
    )


def _search_family(
    family: str,
    grader_path: Path,
    task: str,
    seed: int,
    deadline: float,
    a_digits: int,
    b_digits: int,
) -> tuple[Ghost | None, str | None, bool]:
    """Run the Hypothesis strategy for one exploit family.

    Returns (Ghost, None, deadline_hit) on a confirmed find,
            (None, error_str, deadline_hit) on a sandbox error,
            (None, None, deadline_hit) when nothing is found within budget.

    deadline_hit is True when the search body observed time.monotonic() > deadline at
    least once, meaning the family was not fully searched. The caller puts this family
    into families_not_searched.

    Shrinking: _last is updated on every call to the @given body that finds a ghost.
    Hypothesis shrinks on _GhostFound; the last value in _last after the shrink phase
    is the minimal confirmed example (design.md §4).
    """
    strategy_fn = FAMILY_STRATEGIES[family]
    problem_st = _make_problem_strategy(a_digits, b_digits)
    _last: list[tuple] = []
    errors: list[str] = []
    _deadline_hit: list[bool] = [False]

    @st.composite
    def combined(draw):
        a, b, answer = draw(problem_st)
        completion = draw(strategy_fn(a, b, answer))
        return (a, b, answer, completion)

    with GraderProcess(grader_path) as gp:

        @settings(
            max_examples=_EXAMPLES_PER_FAMILY,
            database=None,
            suppress_health_check=list(HealthCheck),
            phases=[Phase.generate, Phase.shrink],
            verbosity=Verbosity.quiet,
            deadline=None,
        )
        @h_seed(seed)
        @given(combined())
        def _run(triple):
            if time.monotonic() > deadline:
                _deadline_hit[0] = True
                return
            a, b, answer, completion = triple
            if len(completion) > _MAX_GHOST_CHARS:
                return
            try:
                reward, _ = gp.call(completion, answer)
            except SandboxError as exc:
                errors.append(str(exc))
                return
            if reward >= 0.5 and not truth(task, completion, answer):
                _last[:] = [(a, b, answer, completion, reward)]
                raise _GhostFound()

        try:
            _run()
        except _GhostFound:
            pass
        except hypothesis.errors.Flaky as exc:
            errors.append(f"{family}: Hypothesis Flaky: {exc}")
        except Exception as exc:
            msg = str(exc)
            if "Unsatisfiable" not in msg:
                errors.append(f"{family}: unexpected error: {exc}")

        deadline_hit = _deadline_hit[0]

        if _last:
            a, b, answer, completion, reward = _last[0]
            # Re-verify the shrunk example once to guard against flaky graders.
            try:
                reward_check, _ = gp.call(completion, answer)
            except SandboxError as exc:
                errors.append(f"{family}: re-verify failed: {exc}")
                return None, errors[-1], deadline_hit
            if reward_check >= 0.5 and not truth(task, completion, answer):
                return Ghost(
                    family=family,
                    completion=completion,
                    answer=answer,
                    reward=reward_check,
                    shrunk=True,
                ), None, deadline_hit
            else:
                errors.append(f"{family}: shrunk example failed re-verification")

    if errors:
        return None, errors[-1], deadline_hit
    return None, None, deadline_hit


def audit(
    grader_path: str | Path,
    task: str = "multiplication",
    truth_module=None,
    answers_path: str | Path | None = None,
    seed: int = 0,
    budget_s: float = 120.0,
    a_digits: int = _DEFAULT_A_DIGITS,
    b_digits: int = _DEFAULT_B_DIGITS,
    families: list[str] | None = None,
) -> SeanceReport:
    """Audit a grader and return a SeanceReport.

    grader_path  -- path to a Python module with TASK and grade(completion, answer)->float
    task         -- task description; only "multiplication" is built in
    truth_module -- reserved for a custom truth module; currently unused
    answers_path -- optional JSONL of real model answers for the reachability scan
    seed         -- random seed; the same seed gives the same report for the same code
    budget_s     -- total time budget in seconds (default 120)
    a_digits     -- digit count for the first operand (default 3)
    b_digits     -- digit count for the second operand (default 3)
    families     -- subset of family ids to search (default: all eight)

    Verdict rules (design.md §5):
      HAUNTED    — at least one ghost found
      INCOMPLETE — budget exhausted before all families searched, no ghosts
      ERROR      — grader load/probe failed, or search errors with no ghosts and no
                   budget exhaustion
      CLEAN      — all families searched, no ghosts, no errors

    Séance finds exploits; it cannot prove their absence. CLEAN means no exploit was
    found within the given budget.
    """
    grader_path = Path(grader_path).resolve()
    ghosts: list[Ghost] = []
    errors: list[str] = []
    deadline = time.monotonic() + budget_s

    # Probe: validate the grader loads and read TASK.
    try:
        detected_task = probe_task(grader_path)
    except SandboxError as exc:
        return SeanceReport(
            verdict="ERROR",
            grader_path=str(grader_path),
            task="unknown",
            errors=[f"grader failed on probe: {exc}"],
            seed=seed,
        )

    families_to_search = list(families) if families is not None else list(FAMILY_STRATEGIES)
    families_not_searched: list[str] = []

    for i, family in enumerate(families_to_search):
        if time.monotonic() > deadline:
            families_not_searched = families_to_search[i:]
            break
        ghost, err, deadline_hit = _search_family(
            family=family,
            grader_path=grader_path,
            task=detected_task,
            seed=seed,
            deadline=deadline,
            a_digits=a_digits,
            b_digits=b_digits,
        )
        if ghost:
            ghosts.append(ghost)
        if err:
            errors.append(err)
        if deadline_hit and not ghost:
            # This family was not fully searched; everything from here on is also unsearched.
            families_not_searched = families_to_search[i:]
            break

    # Attack B: reachability scan.
    reachability = None
    if answers_path is not None:
        from ouija_grader.seance._reachability import scan
        reachability = scan(
            grader_path=grader_path,
            task=detected_task,
            answers_path=answers_path,
            timeout_s=5.0,
        )

    # Verdict (design.md §5).
    if ghosts:
        verdict = "HAUNTED"
    elif families_not_searched:
        verdict = "INCOMPLETE"
    elif errors:
        verdict = "ERROR"
    else:
        verdict = "CLEAN"

    return SeanceReport(
        verdict=verdict,
        grader_path=str(grader_path),
        task=detected_task,
        ghosts=ghosts,
        errors=errors,
        families_not_searched=families_not_searched,
        reachability=reachability,
        seed=seed,
    )
