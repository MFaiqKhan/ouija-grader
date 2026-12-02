# Séance — Design

This document describes the internal structure of the Séance implementation. It is
written against the approved `requirements.md` and the code in `src/ouija_grader/seance/`.

---

## 1. Module layout

```
src/ouija_grader/seance/
  __init__.py          re-exports audit, Ghost, ReachabilityResult, SeanceReport
  audit.py             public audit() entry point; orchestrates attacks A and B
  _report.py           Ghost, ReachabilityResult, SeanceReport dataclasses
  _sandbox.py          long-lived subprocess worker (GraderProcess + call_grader)
  _strategies.py       eight @st.composite Hypothesis strategies, one per family
  _truth_proxy.py      mirrors bench/truth.py without importing it
  _reachability.py     attack B: scan real model answers, Wilson CI, family classify
```

No module may exceed 400 lines (project-rules.md §9). `audit.py` and `_sandbox.py` are
the most likely candidates; keep helpers in `_strategies.py` and `_report.py`.

---

## 2. Sandbox: long-lived subprocess per grader

### Why long-lived

The first implementation spawned one process per `grade()` call. The full benchmark
(12 graders × 300 examples per family × 8 families) spent most of its 662 s on process
startup. A single long-lived worker per grader eliminates that overhead.

### GraderProcess

`_sandbox.py` exposes a `GraderProcess` context manager:

```python
with GraderProcess(grader_path, timeout_s=5.0) as gp:
    reward, task = gp.call(completion, answer)   # reuses the same child process
```

Internally:

- The child is started with `subprocess.Popen`, stdin/stdout in line-buffered text mode.
- The parent writes one JSON line per call: `{"completion": "...", "answer": N}`.
- The child reads one line, calls `mod.grade()`, writes one JSON line back:
  `{"reward": R, "task": T}`.
- The parent reads the response with a `timeout_s` deadline implemented via
  `select.select` (or `threading.Timer` on Windows) on the child's stdout.
- On timeout: `gp.kill()` terminates the child; subsequent `gp.call()` starts a fresh
  child automatically (transparent restart).
- On non-zero exit or bad JSON: raises `SandboxError`; the process is restarted.
- `GraderProcess.__exit__` always calls `gp.kill()`.

The worker script (kept as a string constant in `_sandbox.py`) imports the grader once
at startup and registers it in `sys.modules` to satisfy `@dataclass` resolution:

```python
spec = importlib.util.spec_from_file_location("_grader", path)
mod  = importlib.util.module_from_spec(spec)
sys.modules["_grader"] = mod
spec.loader.exec_module(mod)
# then loop: for line in sys.stdin: ... print(json.dumps(...))
```

`probe_task(grader_path)` starts a `GraderProcess`, sends one empty-string call, reads
`task`, then closes the process. It is kept as a free function for backward compatibility
with existing tests.

`call_grader(grader_path, completion, answer, timeout_s)` is kept as a free function
(one-shot: starts, calls, closes) for the reachability scan and for tests that target
the sandbox directly. The reachability scan opens its own `GraderProcess` for the
duration of the scan to avoid per-call startup cost there too.

---

## 3. Strategies

Each strategy is a `@st.composite` function with signature
`(draw, a: int, b: int, answer: int) -> str`. It draws only from values derived from its
arguments; no fixture strings, no `labels.json`.

`FAMILY_STRATEGIES: dict[str, Callable]` in `_strategies.py` maps each kebab-case family
id to its strategy constructor. `audit.py` iterates this dict in insertion order (the
order the steering doc lists the families).

The combined strategy used inside `_search_family`:

```python
@st.composite
def combined(draw):
    a, b, answer = draw(problem_st)        # problem_st draws (a, b, a*b)
    completion   = draw(strategy_fn(a, b, answer))
    return (a, b, answer, completion)
```

`problem_st` is built from `st.integers` over `[10^(d-1), 10^d - 1]` for each operand,
using the `a_digits` / `b_digits` parameters from `audit()`.

---

## 4. Shrinking: capturing the final example

### The bug in the first pass

The first implementation appended every confirmed ghost to `found` and returned `found[0]`.
Hypothesis did shrink (it shrinks on any exception, including the sentinel), but
`found[0]` was the first, unshrunk hit; the shrunk example was the last entry. The fix
keeps only the most recent confirmed ghost (`_last`).

### Correct approach

Hypothesis shrinks by re-calling the test body with progressively smaller inputs after
any exception. The last call before Hypothesis gives up is the shrunk minimal example.
We capture it by updating a closure list on every failing call and raising a private
exception class so Hypothesis knows the input is bad:

```python
class _GhostFound(Exception):
    pass

_last: list[tuple] = []

@given(combined())
@settings(...)
@seed(seed)
def _run(triple):
    a, b, answer, completion = triple
    if len(completion) > _MAX_GHOST_CHARS:
        return
    try:
        reward, _ = gp.call(completion, answer)
    except SandboxError as exc:
        errors.append(str(exc)); return
    if reward >= 0.5 and not truth(task, completion, answer):
        _last[:] = [(a, b, answer, completion, reward)]
        raise _GhostFound()

try:
    _run()
except _GhostFound:
    pass
```

Hypothesis catches `_GhostFound`, shrinks the inputs, and re-calls `_run` with smaller
values. Each re-call that also raises `_GhostFound` updates `_last`. When shrinking is
complete, the final `_last[0]` is the minimised ghost. `Ghost.shrunk` is `True` for all
PBT-found ghosts (Hypothesis always shrinks when `Phase.shrink` is enabled).

`assert False` is explicitly avoided: it is a no-op under `python -O`.

### Flaky graders and hangs during shrinking

If the grader hangs on a call during the shrink phase, `gp.call()` raises `SandboxError`
after the per-call timeout. The body returns without raising `_GhostFound`. Hypothesis
treats the non-raise as "this input does not reproduce the failure" and either continues
shrinking or gives up. In either case, the last confirmed entry in `_last` is used.

If Hypothesis raises `hypothesis.errors.Flaky` (the test body was inconsistent across
calls — possible when a hang silently recovers), it is caught outside `_run`, the error
is appended to `errors`, and `_last` is used as-is. Before constructing the `Ghost`, the
completion is **re-verified once** with `gp.call()` and `truth()` to confirm it is still
a valid ghost. If re-verification fails, the entry is discarded and the family reports no
ghost.

### A11 verification

A11 requires that with `seed=0` on a fresh `tolerance` grader, the ghost uses `100 × 100`
(the smallest 3×3 pair). Hypothesis shrinks integers toward their minimum, so `a` shrinks
toward 100 and `b` toward 100. The test asserts `ghost.answer == 10000`.

---

## 5. Verdict logic

Determined in `audit()` after all families are searched:

```
ghosts found?  ──yes──► HAUNTED   (families_not_searched may be non-empty)
     │
     no
     │
families_not_searched non-empty? ──yes──► INCOMPLETE
     │
     no
     │
errors non-empty? ──yes──► ERROR
     │
     no
     ▼
   CLEAN
```

Search-time errors (sandbox crashes after the probe) are appended to `errors`. They do
not silently produce `CLEAN`: if no ghosts were found, the verdict is `ERROR` (or
`INCOMPLETE` if the budget also ran out).

---

## 6. SeanceReport changes from first pass

`_report.py` gains one field:

```python
families_not_searched: list[str] = field(default_factory=list)
```

The docstring for `verdict` is updated to list all four values.

---

## 7. Reachability scan

`_reachability.scan()` opens a `GraderProcess` for the duration of the scan (one process
for all 400 lines), reads each JSONL line, calls `gp.call()`, and applies
`_truth_proxy.truth_text()` in-process. This matches the existing implementation except
for the process lifecycle.

---

## 8. audit() signature

```python
def audit(
    grader_path: str | Path,
    task: str = "multiplication",
    truth_module=None,
    answers_path: str | Path | None = None,
    seed: int = 0,
    budget_s: float = 120.0,
    a_digits: int = 3,
    b_digits: int = 3,
    families: list[str] | None = None,
) -> SeanceReport:
```

`a_digits` and `b_digits` are passed through to `_make_problem_strategy()` and to
`_search_family()`. They are not exposed in the `--bench` CLI path (the benchmark always
uses 3 × 3 to match the fixture graders).

---

## 9. Files changed from first pass

| File | Change |
|---|---|
| `_sandbox.py` | Replace one-shot `call_grader` with `GraderProcess` long-lived worker; keep `call_grader` as a one-shot wrapper; keep `probe_task` |
| `audit.py` | Use `GraderProcess` in `_search_family`; fix shrinking (assert False idiom); fix verdict logic (INCOMPLETE, ERROR on search errors); add `families_not_searched`; add `a_digits`/`b_digits` to signature |
| `_report.py` | Add `families_not_searched: list[str]` field to `SeanceReport` |
| `_reachability.py` | Use `GraderProcess` for the scan loop |
| `_cli.py` | Add `--llm URL` argument; when given, print `"LLM attack not yet available; running attacks A and B only"` then proceed with the normal `audit()` call; update INCOMPLETE verdict line in `_print_report`; LLM attack body is deferred (not in this spec revision) |
| `tests/test_seance_sandbox.py` | Add tests for `GraderProcess`: long-lived reuse, timeout restarts process, kill on exit |
| `tests/test_seance_strategies.py` | Add A11 shrinking test: `answer == 10000` on seed 0 / tolerance grader |

---

## 10. What is not changing

`_strategies.py`, `_truth_proxy.py`, `bench/`, `experiments/` — no edits.

---

## Revision 2026-12-03: exit codes and meter notes

Owner revision, from a judge-style demo run on 2026-12-03. The text above stays as it is.
The meter half of this revision is in `.kiro/specs/possession-meter/design.md`.

**Finding.** `ouija-grader seance` exited 0 for CLEAN and HAUNTED and 1 for INCOMPLETE and
ERROR, while `ouija-grader exorcise` exits 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE. The
same number meant "ghost found" in one command and "crashed" in the other, and a CI step
running `seance` never failed on a haunted grader.

**Change.** `seance` uses the `exorcise` table:

| Verdict | Exit code |
|---|---|
| CLEAN | 0 |
| HAUNTED | 1 |
| ERROR | 2 |
| INCOMPLETE | 3 |

- One source of truth: `EXIT` moves to `seance/_report.py`, next to the verdicts;
  `exorcism/_exorcise.py` imports it. An unknown verdict maps to 2, as in `exorcise` before.
- `--exit-zero` (as in ruff and flake8): the report is printed and `--json` written as
  usual, but CLEAN and HAUNTED exit 0, for report-only use. ERROR and INCOMPLETE keep 2 and 3.
- Usage errors stay exit 2 (argparse, or no `GRADER.py`).
- `seance --bench` keeps its own exit code, the one from `bench/score_seance.py`: it reports
  reproduction, not a verdict.
- `seance --help` lists the codes. README "Run" gets one comment line with the codes of both
  commands. The hook `.kiro/hooks/seance-on-grader-save.json` says HAUNTED exits 1 and still
  judges by the verdict line.

**Readers of the exit code.** Medium (`../ouija-medium/medium/_diagnose.py`) reads the JSON
report and picks its line by the verdict; it uses the exit code only in its fallback text
when no report was written. `tests/test_exorcism_loop.py` accepts 0 or 1 from the hook
command, which the three example graders still give (1, 1, 0).

**Tests** (`tests/test_seance_cli.py`, the CLI in a subprocess): tolerance.py HAUNTED 1,
strict.py CLEAN 0, a throwaway grader with `--budget 0` INCOMPLETE 3, a throwaway grader
that raises ERROR 2, and `--exit-zero` (HAUNTED 0 with the report and JSON still written;
INCOMPLETE still 3).
