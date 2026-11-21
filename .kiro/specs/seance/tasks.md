# Séance — Tasks

One task per file change listed in design.md §9, plus test tasks for A11 and the
hang-restart behaviour, plus a final verification task. Each task names the acceptance
criteria it serves. Complete them in order; run the full test suite before marking any
task done.

---

## T1 — `_sandbox.py`: long-lived GraderProcess

**Serves:** G1 (benchmark time), A4, A8

Replace the one-shot `call_grader` implementation with a `GraderProcess` context manager
that keeps a single child process alive for the lifetime of the `with` block.

**Specification:**

- `GraderProcess(grader_path, timeout_s=5.0)` starts a child via `subprocess.Popen`
  with stdin and stdout in line-buffered text mode.
- The worker loop in the child reads one JSON line per call
  (`{"completion": "...", "answer": N}`), calls `mod.grade()`, writes one JSON line back
  (`{"reward": R, "task": T}`), and loops. The grader is imported once at startup with
  `sys.modules["_grader"] = mod` before `exec_module`.
- `gp.call(completion, answer) -> tuple[float, str]` sends one request and reads the
  response within `timeout_s`. Timeout implementation: `select.select` on the child's
  stdout fd (POSIX) or a `threading.Timer` sentinel (Windows).
- On timeout: kill the child; set internal state so the next `gp.call()` starts a fresh
  child transparently (auto-restart).
- On non-zero exit or bad JSON: raise `SandboxError`; auto-restart.
- `GraderProcess.__exit__` always kills the child process.
- Keep `call_grader(grader_path, completion, answer, timeout_s)` as a one-shot wrapper
  (opens a `GraderProcess`, makes one call, closes it). Used by existing tests and the
  reachability scan when it needs only one call.
- Keep `probe_task(grader_path, timeout_s)` unchanged in signature; internally use
  `GraderProcess`.

**Tests to add in `tests/test_seance_sandbox.py`:**

- `test_graderprocess_reuses_child`: call `gp.call()` twice; assert both succeed and
  return the same `task` string.
- `test_graderprocess_restart_after_timeout`: use a grader whose first call sleeps
  forever and whose second call returns normally; assert the first call raises
  `SandboxError` and the second call (after auto-restart) succeeds.
- `test_graderprocess_kill_on_exit`: after the `with` block, assert the child PID is no
  longer alive.

---

## T2 — `audit.py`: use GraderProcess, fix shrinking, fix verdict, add fields

**Serves:** G1, G2, G3, A4, A5, A9, A11

### 2a. Use GraderProcess in `_search_family`

Open one `GraderProcess` at the start of `_search_family` and pass `gp` into the
`@given` body. Close it via the context manager on exit.

### 2b. Fix shrinking

Replace the `_Found` sentinel / `found[0]` pattern with the `_GhostFound` idiom from
design.md §4:

- Define `class _GhostFound(Exception): pass` at module level (not inside the function).
- Inside the `@given` body, on a confirmed ghost: update `_last[:] = [...]`, then
  `raise _GhostFound()`.
- Outside `_run()`: `except _GhostFound: pass`.
- Read the result from `_last[0]` after `_run()` returns.
- On `hypothesis.errors.Flaky` or any unexpected exception from `_run()`: append to
  `errors`; if `_last` is non-empty, re-verify the last entry with `gp.call()` and
  `truth()`; use it as the ghost only if re-verification passes.

### 2c. Fix verdict logic

After the family loop, determine the verdict using the decision tree in design.md §5:

1. Any ghosts → `HAUNTED`.
2. `families_not_searched` non-empty and no ghosts → `INCOMPLETE`.
3. `errors` non-empty and no ghosts and budget not exhausted → `ERROR`.
4. Otherwise → `CLEAN`.

### 2d. Add `families_not_searched` tracking

Before the family loop, record which families will be searched. After the loop, set
`families_not_searched` to any families that were not reached because the budget ran out.

### 2e. Update signature

Add `a_digits: int = 3` and `b_digits: int = 3` and pass them to
`_make_problem_strategy()` and `_search_family()`.

---

## T3 — `_report.py`: add `families_not_searched` field

**Serves:** G3, A5

Add `families_not_searched: list[str] = field(default_factory=list)` to `SeanceReport`.
Update the `verdict` docstring to list all four values: `HAUNTED`, `CLEAN`, `INCOMPLETE`,
`ERROR`.

---

## T4 — `_reachability.py`: use GraderProcess for the scan loop

**Serves:** G1, A4, A10

Open one `GraderProcess` for the duration of `scan()` rather than calling the one-shot
`call_grader` per line. Close it via the context manager after all lines are processed.
No other logic changes.

---

## T5 — `_cli.py`: INCOMPLETE verdict, --llm stub

**Serves:** A4 (INCOMPLETE display), deferred Attack C

- Add `"INCOMPLETE"` to the verdict display dict in `_print_report` with text
  `"⚠  INCOMPLETE — budget exhausted before all families were searched"`.
- Add `--llm URL` argument to the `seance` subparser (type `str`, default `None`).
- In `_cmd_seance`: if `args.llm` is set, print
  `"LLM attack not yet available; running attacks A and B only"` then proceed with the
  normal `audit()` call. Never exit without auditing when `--llm` is given.
- In `_run_bench`: update the per-grader status line to include `"INCOMPLETE"` as a
  possible outcome alongside `"HAUNTED"`, `"CLEAN"`, `"ERROR"`.

---

## T6 — `tests/test_seance_strategies.py`: add A11 shrinking test

**Serves:** A11

Add `test_shrinking_reaches_minimum`:

```python
def test_shrinking_reaches_minimum(grader_tolerance):
    """With seed 0, Hypothesis shrinks to the smallest 3x3 problem: 100 x 100 = 10000."""
    report = audit(grader_tolerance, seed=0, budget_s=30, families=["tolerance"])
    assert report.verdict == "HAUNTED"
    ghost = report.ghosts[0]
    assert ghost.shrunk is True
    assert ghost.answer == 10000, (
        f"Expected shrunk answer 10000 (100x100), got {ghost.answer}. "
        f"completion: {ghost.completion!r}"
    )
```

---

## T7 — `tests/test_seance_sandbox.py`: add hang-restart test

**Serves:** A8, G1

Add `test_graderprocess_restarts_after_hang`. The grader hangs when `completion` is
non-empty (the probe sends an empty string, so it succeeds):

```python
# grader source written to tmp_path/hang_grader.py
import time
TASK = "text"
def grade(completion, answer):
    if completion:
        time.sleep(9999)  # hang on any non-empty completion
    return 0.0            # probe (empty completion) returns immediately
```

Run `audit(gf, seed=0, budget_s=15, families=["tolerance"])`. Assert:

- `audit()` returns a `SeanceReport` (no exception escapes).
- `report.task == "text"` (the probe succeeded).
- `report.errors` contains at least one timeout-related error message.
- `report.verdict in ("ERROR", "INCOMPLETE")` (not `"CLEAN"`, not `"HAUNTED"`).

---

## T8 — Verification: run pytest and benchmark, record output

**Serves:** A1–A11, A4 (< 600 s)

Run the following commands in order and paste the complete output here when done.

```bash
# 1. Full test suite
python -m pytest tests/ -v

# 2. Full benchmark, timed
time ouija-grader seance --bench
```

**Acceptance gate (requirements thresholds):**

- All tests pass (0 failures).
- `score_seance.py` output: `leaky found >= 7/8`, `false alarms <= 1/4`,
  `minimal examples True`. (Expected result from first pass: `8/8`, `0/4`.)
- Elapsed time reported by `time` is under 600 s.

Paste the actual output of both commands in the task completion comment. Do not mark
this task done until the output is pasted and all three gates pass.
