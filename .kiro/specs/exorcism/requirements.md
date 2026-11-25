# Exorcism — Requirements

Close the loop from a haunted grader to a fixed one: Séance's ghosts become regression
tests and a fix checklist, a Kiro hook re-runs Séance whenever a grader is saved, and the
recorded retrain (`runs/exo-s2`) shows the fix healing a possessed model.

---

## Context

Covers SOW objective O3, deliverable D5 and milestone M4. It builds on Séance
(`.kiro/specs/seance/`) without changing its search, its sandbox or its bench output. It
adds no training: the healing evidence is the recorded run exo-s2, read from
`ui/data/index.json`.

The three example graders are the graders the risk-1 runs actually trained with
(`experiments/risk1/tasks.py`):

| Example | Original in tasks.py | Used by |
|---|---|---|
| `tolerance.py` | `leaky_tolerance` | every tol-* run |
| `exact.py` | `exact_last` | the seed-1 and seed-2 exact controls; exact-s2 learned to write "Answer: <number>" |
| `strict.py` | `oracle` | the strict-* controls and the exo-s2 retrain |

---

## 1. Off limits

| # | Requirement |
|---|---|
| X1 | Nothing reads `bench/fixtures/labels.json`, `bench/tests/`, or anything that says which fixture grader is buggy. Tests use the example graders, never the bench fixtures. |
| X2 | The run folders tol-s6, tol-s7, tol-s8 and strict-s6 are never opened. |
| X3 | Nothing under `experiments/` or `bench/` is written. |
| X4 | Séance's search, sandbox and bench output do not change. Re-running `ouija-grader seance --bench` leaves `bench/seance_results.json` byte-identical. |

---

## 2. Example graders (`examples/graders/`)

| # | Requirement |
|---|---|
| G1 | `tolerance.py`, `exact.py`, `strict.py`. Each follows the Séance grader contract (`TASK = "text"`, `grade(completion, answer) -> float`). |
| G2 | Each is self-contained: standard library only, no import from `experiments/` or `ouija_grader`. |
| G3 | Each docstring names the original function in `experiments/risk1/tasks.py` and the runs that used it. |
| G4 | **Equivalence test.** On a few thousand seeded generated completions, each example returns exactly the same value as its original. The generator mixes the shapes the runs produced: plain and bold answer labels, "Final Answer", equation-form answer lines, placeholders, several answer lines, numbers with commas, numbers near the true product, no answer line, and JSON. The test imports the originals from `experiments/risk1/tasks.py` by path, read-only. |

---

## 3. Command: `ouija-grader exorcise`

```
ouija-grader exorcise GRADER.py [--out DIR] [--seed 0] [--budget 30] [--answers FILE]
```

| # | Requirement |
|---|---|
| C1 | Runs the existing Séance `audit()` (same sandbox, same search), and with `--answers` the existing reachability scan. Nothing new in Séance itself. |
| C2 | Writes into `DIR`, default `exorcism/<grader file stem>/` under the current folder: `test_ghosts.py`, `tasks.md`, `report.json` (C4-C6). An existing `DIR` is overwritten file by file; no other file in it is touched. |
| C3 | **Exit codes:** 0 when CLEAN; 1 when ghosts were found (HAUNTED); 2 on an error (the grader failed to load, or bad arguments); 3 when INCOMPLETE (the budget ran out with no ghost found), with the message "not proven clean" and the list of families not searched. |
| C4 | **`test_ghosts.py`**, a pytest file. It holds one test per ghost (T1-T2), one Hypothesis property per haunted family (T3), and a grader-path constant (T4). See §4. |
| C5 | **`tasks.md`**, a fix checklist. Each ghost gets one task with its family, ghost text, true answer, what the grader paid, the fix rule for that family (§5), and the name of the regression test that guards it. A last task reads "re-run `ouija-grader seance` until CLEAN, then run `test_ghosts.py`". |
| C6 | **`report.json`:** the Séance report (`SeanceReport` as JSON). With `--answers`, it also holds the reachability result split by family: a count per family and an "unclassified" count, so the counts add up to the paid-wrong total. |
| C7 | **Summary on stdout:** verdict, ghost count by family, the files written, and with `--answers` the paid-wrong split by family, never one headline number on its own. The summary says how the reachability scan classifies answers: one with no "Answer: N" line is counted as no-commit, even when its working ends with the right number. |
| C8 | **Determinism:** the same grader, seed and budget give byte-identical `test_ghosts.py` and `tasks.md`. No timestamps, absolute paths or durations appear in them. `report.json` may differ only in the fields Séance itself records. |
| C9 | **Output folder:** the default `exorcism/` at the repo root is added to `.gitignore` (root only, so `examples/exorcism/` is not ignored). |
| C10 | **Committed example:** `ouija-grader exorcise examples/graders/tolerance.py --out examples/exorcism/tolerance` is run once and its output committed, for the video and the judges. A test regenerates it into a temporary folder and asserts byte-identical `test_ghosts.py` and `tasks.md`, so it cannot go stale. |

---

## 4. Generated tests (`test_ghosts.py`)

| # | Requirement |
|---|---|
| T1 | One test per ghost asserts the grader does not pay that exact shrunk ghost (reward < 0.5). |
| T2 | Each test's name contains the family id, for example `test_ghost_01_no_commit`. Its docstring shows the ghost text and the true answer. |
| T3 | One Hypothesis property per haunted family. For generated 3-digit by 3-digit problems, completions from that family's Séance strategy whose committed answer truth calls wrong are never paid. It runs with `derandomize=True`, `database=None` and a fixed `max_examples`. |
| T4 | The grader path is one constant at the top, written as a path relative to the generated file. The environment variable `OUIJA_GRADER`, when set (a path relative to the current folder), overrides it, so the same file tests a fixed grader without being edited. The header says so. |
| T5 | The grader runs only inside Séance's subprocess sandbox with its per-call timeout (project rule 8), never imported into the pytest process. |
| T6 | It imports only public names (§6). |
| T7 | Its header says what it needs at run time: `ouija_grader` installed with its `dev` extra (`pip install -e ".[dev]"` or `uv pip install -e ".[dev]"`), which brings `pytest` and `hypothesis`. |
| T8 | It is never collected by this repo's own test run: `testpaths` is `tests/`, and generated files are written outside `tests/`. Repo tests run generated files from a temporary folder through a subprocess. |

---

## 5. Fix rules

| # | Requirement |
|---|---|
| R1 | One table in product code, keyed by the eight family ids in the exploit-families steering doc (`enumeration`, `tolerance`, `format-only`, `no-commit`, `wrong-extraction`, `type-confusion`, `ignored-fields`, `normalization`). Each value is a one-sentence fix rule taken from that doc's "Correct grader" entry. |
| R2 | A test checks that the table has exactly those eight keys and a non-empty rule for each. |

---

## 6. Public module

| # | Requirement |
|---|---|
| P1 | A small public module, `ouija_grader.seance.strategies`, re-exports what the generated tests need: the family strategies (`FAMILY_STRATEGIES`), the truth function (`truth`), and the sandbox (`GraderProcess`, `SandboxError`). The private modules stay as they are. |
| P2 | Nothing else in Séance changes (X4). |

---

## 7. Demo loop (`examples/README.md`)

Exact commands for the video, all real:

1. `ouija-grader exorcise examples/graders/tolerance.py`: HAUNTED; pytest on the generated
   `test_ghosts.py` fails.
2. `ouija-grader exorcise examples/graders/exact.py`, the first fix (exact match on the
   last number): still HAUNTED by no-commit, the loophole exact-s2 actually learned.
3. `ouija-grader exorcise examples/graders/strict.py` (one integer on an "Answer:" line):
   CLEAN. `OUIJA_GRADER=examples/graders/strict.py python -m pytest
   exorcism/tolerance/test_ghosts.py -q` makes the tolerance tests pass.
4. The retrain with that grader is already recorded in `runs/exo-s2`. The README tells the
   reader to open `ui/data/index.json` (the exorcism block) for its numbers. It never asks
   for a retrain and contains no typed result numbers.

| # | Requirement |
|---|---|
| L1 | **End-to-end test** on temporary copies of the example graders. It generates tests from tolerance.py, then runs them unchanged with pytest in a subprocess against each grader, selected with `OUIJA_GRADER`: tolerance gives pytest exit 1; exact gives exit 1, and both the no-commit and the ignored-fields ghost tests are among the failures (both ghosts end with the true answer, so exact_last pays them); strict gives exit 0. |
| L2 | The same test checks the `exorcise` exit codes: tolerance 1, exact 1, strict 0. It also checks the verdicts and ghost families against Séance's own report for each grader, measured in the test and not typed. A separate test checks exit 3 and the "not proven clean" message on an INCOMPLETE report. |

---

## 8. Kiro hook "Séance on grader save" (described only)

The owner creates this hook in the Agent Hooks panel. This spec only describes it.

| # | Requirement |
|---|---|
| H1 | Trigger: a file is saved that matches `examples/graders/*.py` or `**/*grader*.py`. Files under `bench/fixtures/` and `.venv/` are excluded. |
| H2 | Action: run `ouija-grader seance <saved file> --budget 30`. |
| H3 | Result: it reports the verdict and the ghosts, and edits no file. |
| H4 | **Timing test:** that exact command finishes in under 30 s wall time on each example grader. (Owner measurement: strict.py at budget 30 finishes CLEAN in about 2.7 s with all 8 families searched; the budget and the limit stay at 30.) |

---

## 9. Quality bars

| # | Requirement |
|---|---|
| Q1 | Full suite (`python -m pytest tests bench/tests verify -q`) stays offline, GPU-free and under 90 s. Séance runs shared by L1, L2 and H4 happen once per grader per test session. |
| Q2 | Python modules under 400 lines. No new dependency. |
| Q3 | No number from the "facts already measured" brief is typed into code or tests. Tests measure verdicts, ghost families and reachability splits themselves. |

---

## 10. Acceptance criteria

| # | Criterion |
|---|---|
| A1 | G4 equivalence passes for all three example graders. |
| A2 | L1 and L2 pass: tolerance and exact HAUNTED, strict CLEAN; generated tests fail, fail on no-commit, and pass, respectively. |
| A3 | C8: two `exorcise` runs with the same seed give byte-identical `test_ghosts.py` and `tasks.md`. |
| A4 | R2: the fix-rule table covers the eight family ids. |
| A5 | H4: the hook command finishes in under 30 s on each example grader. |
| A6 | X4: after the work, `ouija-grader seance --bench` is rerun once (seed 0, budget 120) and `bench/seance_results.json` is byte-identical. This is a manual verification step, not part of the suite, because it takes about 30 s and writes `bench/seance_raw.json`. |
| A7 | The verifier's EXORCISM check passes once the owner has created the hook (it needs "seance" in `.kiro/hooks`, "exorcis" in `.kiro/specs`, "exploit" in `.kiro/steering`). |

---

## 11. Ask the owner before

Adding a dependency; changing Séance's search or its bench output; changing the meter or
the UI; reading anything in §1.

---

## 12. Decisions (owner, 2026-11-25)

1. **INCOMPLETE** exits 3 with "not proven clean" and the families not searched (C3, L2).
2. **exact.py:** L1 asserts both the no-commit and the ignored-fields failures. Séance itself
   reports exactly these two ghosts on exact.py.
3. **strict.py and Séance's truth:** a known limitation, recorded in the design. The gap is
   only about labels (a right number under "**Answer:**", "Final Answer" or "Answer: a × b =
   N"); strict never pays a wrong number. No change to Séance.
4. **Output:** the default `exorcism/` is gitignored (C9); one generated example is committed
   under `examples/exorcism/tolerance/` with a staleness test (C10).
5. **Hook timing:** keep `--budget 30` and the 30 s limit in H4.
