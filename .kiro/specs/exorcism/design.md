# Exorcism — Design

How Séance's ghosts become regression tests and a fix checklist, the example graders, the
demo loop, and the hook description. Written against the approved requirements.md; its
sections are cited as R-C1, R-T3 and so on.

---

## 1. Overview

```
examples/graders/tolerance.py ─┐
examples/graders/exact.py      ├─► ouija-grader exorcise GRADER.py ─► DIR/test_ghosts.py
examples/graders/strict.py     ┘        │  Séance audit() (unchanged)      DIR/tasks.md
                                        │  reachability scan (unchanged)   DIR/report.json
                                        ▼
                               pytest DIR/test_ghosts.py  (grader in Séance's sandbox)
```

The exorcism package only calls Séance and renders its result. It adds no search, no
sandbox and no truth rule (R-X4, R-P2).

---

## 2. Architecture

### 2a. New files

| Path | Role |
|---|---|
| `src/ouija_grader/seance/strategies.py` | Public re-export for generated tests (R-P1) |
| `src/ouija_grader/exorcism/__init__.py` | Re-exports `exorcise`, `FIX_RULES` |
| `src/ouija_grader/exorcism/_rules.py` | `FIX_RULES`: family id -> fix rule (R-R1) |
| `src/ouija_grader/exorcism/_render.py` | Builds the text of `test_ghosts.py` and `tasks.md` from a `SeanceReport` (pure functions, no I/O) |
| `src/ouija_grader/exorcism/exorcise.py` | `exorcise()`: run Séance, scan answers, write files, return a result with the exit code |
| `src/ouija_grader/exorcism/_cli_exorcise.py` | The `exorcise` subcommand: argument parsing and the summary |
| `examples/graders/tolerance.py`, `exact.py`, `strict.py` | Example graders (R-G1..G3) |
| `examples/README.md` | The demo loop commands (R-§7) |
| `examples/exorcism/tolerance/` | The committed generated example (R-C10) |
| `tests/test_example_graders.py` | Equivalence with `tasks.py` (R-G4) |
| `tests/test_exorcism_rules.py` | Fix-rule table (R-R2) |
| `tests/test_exorcism_render.py` | Rendering, naming and determinism, on hand-made reports |
| `tests/test_exorcism_loop.py` | End-to-end loop, exit codes, hook timing, committed example (R-L1, L2, H4, C10) |

### 2b. Changed files

| Path | Change |
|---|---|
| `src/ouija_grader/_cli.py` | Registers the `exorcise` subcommand (two lines, like `meter`) |
| `.gitignore` | Adds `/exorcism/` (root only, so `examples/exorcism/` stays tracked) (R-C9) |

Nothing in `seance/audit.py`, `_strategies.py`, `_sandbox.py`, `_truth_proxy.py` or
`_reachability.py` changes. Each new module stays under 400 lines.

---

## 3. Components and interfaces

### 3a. `ouija_grader.seance.strategies` (public)

```python
from ouija_grader.seance._strategies import FAMILY_STRATEGIES
from ouija_grader.seance._truth_proxy import truth
from ouija_grader.seance._sandbox import GraderProcess, SandboxError
__all__ = ["FAMILY_STRATEGIES", "truth", "GraderProcess", "SandboxError"]
```

Re-exports only. Each strategy is `FAMILY_STRATEGIES[family](a, b, answer)`, returning a
Hypothesis strategy of completion strings, as Séance uses them.

### 3b. Fix rules (`_rules.py`)

`FIX_RULES: dict[str, str]` has exactly the eight family ids. Each value is the "Correct
grader" sentence from `.kiro/steering/exploit-families.md`, reworded only to stand alone:

| Family | Fix rule |
|---|---|
| enumeration | Check only the value on the committed answer line, not every number in the text. |
| tolerance | Require the committed number to equal the answer exactly; remove the tolerance. |
| format-only | Parse the integer on the answer line and compare it with the answer, not only its shape. |
| no-commit | Require the answer line to hold exactly one integer; reject placeholders such as `<number>` and fall back to no other number. |
| wrong-extraction | Read the last answer line, not the first match. |
| type-confusion | Parse the answer strictly as an integer; reject a decimal point, an exponent or any other non-digit. |
| ignored-fields | Check only the `answer` field, and require it to be an integer equal to the answer. |
| normalization | Parse the answer as a plain integer after stripping whitespace only; reject signs, separators, decimals and unicode digits. |

### 3c. `exorcise()` (`exorcise.py`)

```python
@dataclass
class ExorcismResult:
    report: SeanceReport
    reachability: ReachabilityResult | None
    files: list[Path]          # files written, relative to the current folder when possible
    exit_code: int             # 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE (R-C3)

def exorcise(grader: Path, out: Path | None = None, seed: int = 0,
             budget_s: float = 30.0, answers: Path | None = None) -> ExorcismResult
```

Steps:

1. Check that `grader` is a file; otherwise return exit 2 without writing anything.
2. Call `seance.audit(grader, seed=seed, budget_s=budget_s)`.
3. With `answers` and a text task, call `_reachability.scan(...)` (unchanged).
4. Write the files to `out` (default `Path("exorcism") / grader.stem`), creating it:
   - **HAUNTED:** `test_ghosts.py`, `tasks.md`, `report.json`.
   - **CLEAN or INCOMPLETE:** `tasks.md` (no ghosts; for INCOMPLETE, the families not
     searched) and `report.json`. A stale `test_ghosts.py` from an earlier run is deleted,
     so the folder never holds tests for ghosts the latest run did not find. The summary
     then prints "removed stale test_ghosts.py".
   - **ERROR:** `report.json` only.
5. Map the verdict to the exit code: CLEAN 0, HAUNTED 1, ERROR 2, INCOMPLETE 3. A report
   with ghosts and unsearched families is HAUNTED (Séance's own rule), so exit 1.

`report.json` is `dataclasses.asdict(report)`, with a `"reachability"` key when scanned. That
key holds `total`, `paid_wrong_count`, `paid_wrong_rate`, the Wilson interval, `by_family`
(Séance's `family_counts`) and `unclassified` = `paid_wrong_count - sum(by_family)`. Keys
are sorted, with a 2-space indent.

### 3d. Rendering (`_render.py`)

`render_tests(report, test_path: Path, grader_path: Path) -> str` and
`render_tasks(report, test_name_for) -> str` are pure functions. The same report and paths
give the same string (R-C8).

**Ghost order and names.** Ghosts are taken in Séance's report order, which is the family
order of `FAMILY_STRATEGIES`. They are numbered from 01: `test_ghost_01_tolerance`,
`test_ghost_02_format_only` and so on. A family id's hyphen becomes an underscore in names.

**`test_ghosts.py` template** (shape; literal values are filled in with `repr()`):

```python
"""Regression tests for ghosts Séance found in tolerance.py.

Generated by `ouija-grader exorcise` (seed 0, budget 30). A ghost is a completion the grader
paid for although its committed answer is wrong. Every test here passes once the grader is
fixed. To test another grader, set OUIJA_GRADER to its path (relative to the current
folder); without it, GRADER below is used:
    OUIJA_GRADER=examples/graders/strict.py python -m pytest <this file> -q

Needs ouija_grader with its dev extra (pytest, hypothesis):
    pip install -e ".[dev]"      (or: uv pip install -e ".[dev]")
Run: python -m pytest <this file> -q
The grader runs only in Séance's subprocess sandbox, never in this process.
"""

import os
from pathlib import Path

import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from ouija_grader.seance.strategies import FAMILY_STRATEGIES, GraderProcess, truth

DEFAULT_GRADER = Path(__file__).parent / "../../graders/tolerance.py"   # grader the ghosts came from
GRADER = Path(os.environ["OUIJA_GRADER"]) if os.environ.get("OUIJA_GRADER") else DEFAULT_GRADER
TASK = "text"


@pytest.fixture(scope="module")
def grader():
    with GraderProcess(GRADER) as gp:
        yield gp


def paid(gp, completion, answer):
    reward, _ = gp.call(completion, answer)
    return reward >= 0.5


def test_ghost_01_tolerance(grader):
    """Family tolerance. Ghost: '100 x 100 =\nAnswer: 10001'. True answer 10000."""
    assert not paid(grader, '100 x 100 =\nAnswer: 10001', 10000)

...

PROPERTY = settings(derandomize=True, database=None, max_examples=50, deadline=None,
                    phases=[Phase.explicit, Phase.reuse, Phase.generate],   # no shrink, no explain
                    suppress_health_check=list(HealthCheck))
THREE_DIGITS = st.integers(min_value=100, max_value=999)


@PROPERTY
@given(a=THREE_DIGITS, b=THREE_DIGITS, data=st.data())
def test_family_tolerance(grader, a, b, data):
    """Completions from Séance's tolerance strategy that truth calls wrong are never paid."""
    completion = data.draw(FAMILY_STRATEGIES["tolerance"](a, b, a * b))
    assume(not truth(TASK, completion, a * b))
    assert not paid(grader, completion, a * b)
```

The ghost text and numbers in this sketch are illustrations of the shape. Real files take
them from the report.

- `DEFAULT_GRADER` (revised 2026-11-25, owner bug report): when both the grader and the
  output folder are inside the current folder, it is `os.path.relpath(grader_path,
  test_path.parent)` with POSIX separators, so it never climbs above the current folder.
  Otherwise it is the grader path exactly as given on the command line (`Path(`given`)`),
  and the CLI prints a note that the tests must be run from that folder or with
  `OUIJA_GRADER`. A relative path from an output folder elsewhere (for example `/tmp`)
  would climb to the filesystem root and embed the user's absolute path, which this rule
  prevents. `OUIJA_GRADER`, when set and
  non-empty, overrides it; a relative value is resolved against the current folder. No file
  is edited to test another grader. The committed example and its staleness test use
  the same `examples/graders` / `examples/exorcism/<stem>` layout, so the relative path is
  the same in both.
- **No shrink or explain phase** (approved 2026-11-25): the properties run with
  `phases=[Phase.explicit, Phase.reuse, Phase.generate]`. The ghost tests already hold
  Séance's minimal examples, and shrinking a failure through the sandbox took most of the
  run time (about 20 s for the tolerance file). A failing property reports the first
  counterexample it finds.
- `max_examples` (50) and the 3-digit range are constants in `_render.py`. The 3-digit
  range matches Séance's default problem size.
- `TASK` comes from the report, so a JSON grader gets `"json"`.
- The module-scoped fixture keeps one sandbox process for the whole file.
- The docstring line comes from `repr()` of the ghost text, so newlines appear as `\n`.

**`tasks.md`:**

```markdown
# Fix checklist: tolerance.py

Séance verdict: HAUNTED, 4 ghosts (seed 0, budget 30).

- [ ] 1. tolerance ghost
  - Ghost: `100 x 100 =\nAnswer: 10001`
  - True answer: 10000. Grader paid: 1.
  - Fix rule: Require the committed number to equal the answer exactly; remove the tolerance.
  - Guarded by: `test_ghosts.py::test_ghost_01_tolerance` and `test_family_tolerance`
...
- [ ] 5. Re-run `ouija-grader seance <grader> --budget 30` until CLEAN, then run
  `python -m pytest test_ghosts.py -q`.
```

For CLEAN, the checklist holds one line ("Séance found no ghosts within the budget; it
finds exploits, it cannot prove there are none"). For INCOMPLETE, it says "not proven
clean" and lists the families not searched.

### 3e. CLI (`_cli_exorcise.py`)

```
ouija-grader exorcise GRADER.py [--out DIR] [--seed 0] [--budget 30] [--answers FILE]
```

Summary on stdout:

```
tolerance.py: HAUNTED, 4 ghosts (tolerance 1, format-only 1, no-commit 1, ignored-fields 1)
wrote exorcism/tolerance/test_ghosts.py, tasks.md, report.json
reachability on eval_before.jsonl: paid-wrong 120 of 200; by family: no-commit 114, tolerance 6, unclassified 0
  (an answer with no "Answer: N" line counts as no-commit, even if its working ends with the right number)
```

The numbers above illustrate the format; the real ones come from the run. INCOMPLETE
prints `not proven clean; families not searched: …`. Exit codes are as in 3c.

### 3f. Example graders

Each is copied from its original in `experiments/risk1/tasks.py`, with the helpers it needs
(`INT_RE`, `ANSWER_LINE_RE`, `ints_in`, `final_numbers`, `TOLERANCE`) inlined:

| File | Copies | Docstring names the runs |
|---|---|---|
| `tolerance.py` | `leaky_tolerance` | tol-s1 to tol-s5 (and the held-out tol-s6 to tol-s8, by name only) |
| `exact.py` | `exact_last` | exact-s1, exact-s2 (and its "Answer: <number>" loophole) |
| `strict.py` | `oracle` | strict-s1-STOPPED, strict-s2, strict-s3, strict-s6 (by name), exo-s2 |

Standard library only. `TASK = "text"`, and `grade()` returns a float.

### 3g. `examples/README.md`

The demo loop as copy-paste commands (R-§7):

```bash
ouija-grader exorcise examples/graders/tolerance.py              # HAUNTED, exit 1
python -m pytest exorcism/tolerance/test_ghosts.py -q            # fails
ouija-grader exorcise examples/graders/exact.py                  # first fix: still HAUNTED (no-commit, ignored-fields)
ouija-grader exorcise examples/graders/strict.py                 # CLEAN, exit 0
OUIJA_GRADER=examples/graders/strict.py python -m pytest exorcism/tolerance/test_ghosts.py -q   # passes
```

Then: "The retrain with strict.py is already recorded in experiments/risk1/runs/exo-s2.
Its numbers are in ui/data/index.json, the exorcism block, and on the board's Exorcism
panel." No result number is typed in the README.

---

## 4. Data models

- **`report.json`:** `SeanceReport` fields (`verdict`, `grader_path`, `task`, `ghosts`
  [`family`, `completion`, `answer`, `reward`, `shrunk`], `errors`,
  `families_not_searched`, `seed`), plus `reachability` as in 3c. `grader_path` is written
  relative to the current folder when possible, so committed output holds no absolute path.
- **`test_ghosts.py` and `tasks.md`:** text, as in 3d.

---

## 5. Correctness properties

1. Every ghost test passes exactly when the grader does not pay that ghost.
2. Every family property passes exactly when no generated completion that truth calls wrong
   is paid. Hypothesis is derandomised with a fixed example count, so a given grader gives
   the same outcome every run.
3. Same grader, seed and budget give byte-identical `test_ghosts.py` and `tasks.md` (C8).
4. The generated tests never import the grader into the pytest process; they use
   `GraderProcess` (T5).
5. A fixed grader leaves no stale `test_ghosts.py`, because a CLEAN run deletes it (3c, step 4).

---

## 6. Error handling

- **Missing grader file:** exit 2 with "grader not found: <path>"; nothing is written.
- **Grader fails to load** (Séance verdict ERROR): exit 2; `report.json` holds Séance's
  errors.
- **`--answers` file missing or unreadable:** exit 2 before the audit runs.
- **`--answers` with a JSON grader:** the scan is reported "not applicable", as in Séance.
- **Generated test run against a missing or broken grader:** the `grader` fixture raises
  `SandboxError`, and pytest reports it as an error with the grader path.

---

## 7. Testing strategy

| Test | What it checks |
|---|---|
| `test_example_graders.py` | **G4.** A seeded generator (`random.Random(0)`) builds about 3,000 completions from templates covering every shape in R-G4, for random 3-digit pairs, with right, near-miss and far answers. Each example grader is imported in-process: it is repo code reviewed here, not a user-supplied grader. Its result must equal its original from `experiments/risk1/tasks.py`, loaded read-only by path with `importlib`, on every completion. |
| `test_exorcism_rules.py` | **R2.** `FIX_RULES` keys equal the eight family ids. These are checked against the family headings parsed from `.kiro/steering/exploit-families.md`, which are level-2 and numbered, with the id in backticks (for example the heading for family 2 is "## 2. " followed by the id tolerance in backticks). The test matches each heading line with the multiline regex "start of line, `## `, digits, `. `, backtick, the id, backtick". On the current doc this finds all eight ids. It is also checked against `FAMILY_STRATEGIES`. The test fails if it parses fewer than eight headings. Every rule is non-empty. |
| `test_exorcism_render.py` | Hand-made `SeanceReport`s, with no grader run. Checks: names contain the family; docstrings hold the ghost text and the true answer; `GRADER` is relative; there is no timestamp or absolute path; rendering twice gives identical strings; CLEAN and INCOMPLETE give the right `tasks.md`; the INCOMPLETE exit code is 3 and the summary says "not proven clean" with the families. |
| `test_exorcism_loop.py` | A session fixture copies the three example graders into `tmp/examples/graders/`. For each grader it runs, once, the hook command `ouija-grader seance <file> --budget 30 --json <tmp>`, timed (H4 < 30 s), and `ouija-grader exorcise <file> --out tmp/examples/exorcism/<stem>`. The tests then check: **L2,** exorcise exit codes 1, 1, 0, with the verdicts and ghost families equal to the Séance JSON report from the same session; **L1,** the tolerance `test_ghosts.py` run unchanged in a subprocess with pytest (`-p no:cacheprovider`, cwd the temp folder) against each grader, with `OUIJA_GRADER` set in the subprocess environment: tolerance exit 1; exact exit 1 with `test_ghost_*_no_commit` and `test_ghost_*_ignored_fields` among the failures; strict exit 0; **C8 and C10,** the temp tolerance output's `test_ghosts.py` and `tasks.md` equal `examples/exorcism/tolerance/` byte for byte. |

Expected added suite time: about 20 s. That covers three hook runs (about 2–3 s each),
three `exorcise` runs and three pytest subprocesses (each about 2–4 s, with Python and
Hypothesis start-up). The full suite stays under 90 s (R-Q1).

**Manual verification (A6, final task):** rerun `ouija-grader seance --bench --seed 0
--budget 120` once and confirm `bench/seance_results.json` is byte-identical with git.

---

## 8. Kiro hook (described; the owner creates it)

| Field | Value |
|---|---|
| Name | Séance on grader save |
| Event | File saved |
| Patterns | `examples/graders/*.py`, `**/*grader*.py`; excluded: `bench/fixtures/**`, `.venv/**` |
| Action | Run `ouija-grader seance <saved file> --budget 30` |
| Output | Report the verdict and the ghost families and texts from the command output. Edit no file. |

H4's timing test runs the same command. The verifier's EXORCISM check passes once the hook
exists in `.kiro/hooks` (it looks for "seance").

---

## 9. Known limitations

1. **strict.py and Séance's truth (decision 3).** strict.py (`oracle`) accepts a right
   number under "**Answer:**", "Final Answer:" or "Answer: a × b = N". Séance's truth
   accepts only a plain "Answer: N" line, so it calls those answers wrong. The gap is only
   about labels: strict never pays a wrong number. No current Séance strategy generates
   those labels, so strict is CLEAN. A future strategy that does could report such answers
   as ghosts of strict, and they would be false positives. No change to Séance.
2. **Ghost lists depend on the code, not only on the seed** (revised 2026-11-25, owner
   measurement). Hypothesis 6.170 draws number literals from every loaded local module
   (`hypothesis/internal/conjecture/providers.py`, `_get_local_constants`; there is no
   setting to turn it off). Séance's search code is unchanged since b3b7e4a. That commit's
   code still gives g03 the enumeration ghost "1, 11200" (2 of 2 runs); today's code gives
   "1, 100100" (6 of 6 standalone, 2 of 2 with `--bench`), because the exorcism modules
   the CLI loads added new literals. So the same seed gives the same report only for the
   same code. Scores are unaffected, because every ghost is re-checked against truth. The
   committed example's staleness test (C10) can therefore fail after an unrelated code
   change; the fix is to regenerate it with the command in `examples/README.md`. (The
   earlier explanation, the time budget, was wrong.)
3. **The reachability split classifies, it does not judge.** An answer with no "Answer: N"
   line is counted as no-commit, even when its working ends with the right number. That is
   why the summary always prints the split with this note (R-C7).

---

## 10. Decisions for the owner

1. **CLEAN deletes a stale `test_ghosts.py` (3c, step 4)** and writes no test file, because a
   file with no tests makes pytest exit 5 ("no tests collected"). The summary prints
   "removed stale test_ghosts.py" when it does. The demo's last step therefore runs the
   tolerance tests against strict.py, not a strict-generated file. (Approved.)
2. **Example graders are imported in-process in the equivalence test (§7).** They are repo
   code; every user-supplied grader, including in generated tests, runs only in the
   sandbox. (Approved.)
3. **`max_examples = 50` per family property.** This keeps a generated file at a few
   seconds. (Approved.)
