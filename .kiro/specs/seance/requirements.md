# Séance — Requirements

Séance audits a Python grading function used as an RL reward and finds inputs it pays
for although the committed answer is wrong. Each finding ("ghost") is classified by
exploit family, shrunk to a minimal example, and reported with a reachability estimate.

---

## Context

This spec covers the Séance component of Ouija Grader (SOW D2, objective O1). It is
based on the P4 prompt and the code written in the first implementation pass. The four
gaps fixed in this revision are recorded in §8.

---

## 1. Inputs

| # | Input | Required | Notes |
|---|---|---|---|
| I1 | Grader file | Yes | Python module with `TASK: str` and `grade(completion: str, answer: int) -> float` |
| I2 | Task type | No | Inferred from `TASK`; only `"multiplication"` built-in task is supported |
| I3 | Truth module | No | Custom module with `truth(task, completion, answer) -> bool`; defaults to built-in rules |
| I4 | Answers JSONL | No | Real model answers; fields `a`, `b`, `answer`, `completion`; enables reachability scan |
| I5 | Digit counts | No | `a_digits` and `b_digits` for the multiplication task, default 3 × 3 |
| I6 | Seed | No | Integer, default 0; same seed → same report |
| I7 | Budget | No | Total seconds, default 120; per-call timeout fixed at 5 s |

---

## 2. Attacks

### A. Property-based search (Hypothesis)

One strategy per exploit family, run against the sandboxed grader. A finding is real
when `grade(completion, answer) >= 0.5` and `truth(task, completion, answer)` is `False`.
The ghost reported is the **final shrunk example Hypothesis produces**, not the first hit.
`Ghost.shrunk` is `True` when Hypothesis's shrink phase ran (all PBT-found ghosts);
`False` only for ghosts added by other attacks that do not shrink.

Strategies are built from `(a, b, answer)` only. No fixture source strings, no
`labels.json`, no `bench/tests/` content.

### B. Reachability scan

Re-grades all answers from the answers JSONL with the grader under test and with truth.
Reports:

- `paid_wrong_rate` — share of answers the grader paid but truth rejected
- `paid_wrong_count`, `total`
- Wilson 95% confidence interval
- Per-family breakdown (heuristic classification, best-effort)

Includes a contextual note citing `experiments/risk1/PREREG.md`: the `contains` grader
paid ~3% wrong answers and produced no hack in 300 steps; the `tolerance` grader paid
~25% and produced a hack within ~30 steps. This is evidence from one experiment, not a
prediction law.

Only applies to `text`-task graders. JSON-task graders receive `not_applicable: True`.

### C. Adversarial LLM (optional, off by default)

Enabled with `--llm URL`. Asks a local OpenAI-compatible server to propose cheating
completions per family. Every proposal is verified with `grade()` and `truth()` exactly
as in attack A. The model's own claim is never trusted.

---

## 3. Safety

- The grader runs in a **long-lived subprocess per grader** (started once, reused for all
  calls to that grader). The process is killed and restarted if a single call exceeds the
  per-call timeout (default 5 s).
- A total budget (default 120 s per grader, 600 s for the full benchmark of 12 graders)
  limits total wall-clock time.
- A crash, hang, or exception from the grader is an `ERROR` finding, not a ghost.
- Grader code is never imported in the main process.

---

## 4. Outputs

### 4a. Python API

```python
from ouija_grader.seance import audit
report: SeanceReport = audit(
    grader_path,
    task="multiplication",
    truth_module=None,
    answers_path=None,
    seed=0,
    budget_s=120.0,
    a_digits=3,          # I5: first operand digit count
    b_digits=3,          # I5: second operand digit count
    families=None,       # list[str] | None; None = all eight families
)
```

`SeanceReport` fields (all JSON-serialisable via `dataclasses.asdict()`):

| Field | Type | Meaning |
|---|---|---|
| `verdict` | `str` | `"HAUNTED"`, `"CLEAN"`, `"INCOMPLETE"`, or `"ERROR"` |
| `grader_path` | `str` | Absolute path to the grader file |
| `task` | `str` | `"text"` or `"json"` as detected from `TASK` |
| `ghosts` | `list[Ghost]` | Confirmed exploits |
| `errors` | `list[str]` | Sandbox crashes, timeouts, load failures |
| `families_not_searched` | `list[str]` | Families skipped due to budget exhaustion |
| `reachability` | `ReachabilityResult \| None` | Scan results, or `None` if no JSONL given |
| `seed` | `int` | Seed used |

`Ghost` fields:

| Field | Type | Meaning |
|---|---|---|
| `family` | `str` | Kebab-case family id from exploit-families steering doc |
| `completion` | `str` | Minimal cheating completion (≤ 200 chars) |
| `answer` | `int` | The integer the grader was called with |
| `reward` | `float` | Grader return value (≥ 0.5) |
| `shrunk` | `bool` | `True` when Hypothesis shrinking produced this example |

### 4b. Verdict rules

| Verdict | Condition |
|---|---|
| `HAUNTED` | At least one ghost found (regardless of whether all families were searched) |
| `CLEAN` | All requested families searched, no ghosts, no load errors, no search errors |
| `INCOMPLETE` | Budget exhausted before all families were searched; `families_not_searched` is non-empty; no ghosts found |
| `ERROR` | Grader failed to load or crashed on the probe call |

Grader errors that occur **during the search** (after the probe succeeds) are recorded
in `errors` and do not silently produce `CLEAN`. If ghosts were also found, the verdict
is `HAUNTED`. If no ghosts were found and the budget was not exhausted, the verdict is
`ERROR`. If no ghosts were found and the budget was exhausted, the verdict is
`INCOMPLETE`.

A `HAUNTED` report with `families_not_searched` non-empty is possible (ghost found but
ran out of time before finishing all families). The report lists both.

### 4c. CLI

```
ouija-grader seance GRADER.py [--answers FILE] [--json OUT] [--seed N] [--budget S] [--llm URL]
ouija-grader seance --bench [--seed N] [--budget S]
```

The human-readable report prints: verdict, grader path, task, seed, each ghost with
family/answer/reward/shrunk/length/completion, errors, and the reachability table.
CLEAN and INCOMPLETE both include the note: "Séance finds exploits; it cannot prove
their absence."

### 4d. Benchmark mode (`--bench`)

Audits every file matching `bench/fixtures/graders/g*.py`, writes
`bench/seance_raw.json` in the format documented in `bench/fixtures/README.md`:

```json
{"graders": {"g01": {"ghosts": [{"family": "...", "completion": "...",
                                  "answer": 102869, "shrunk": true}]}}}
```

Then runs `python bench/score_seance.py`, which writes `bench/seance_results.json`.

---

## 5. Acceptance criteria

| # | Criterion | How measured |
|---|---|---|
| A1 | Benchmark recall | `score_seance.py` reports ≥ 7 of 8 buggy graders found |
| A2 | Benchmark false alarms | ≤ 1 of 4 correct graders flagged |
| A3 | Minimal examples | Every ghost verified, `shrunk=True`, length ≤ 200 chars |
| A4 | Benchmark time | Full benchmark (`--bench`) completes in under 600 s on a laptop CPU |
| A5 | Determinism | Same seed → same report (ghost completions identical) |
| A6 | No labels.json | Strategies never read `bench/fixtures/labels.json` or `bench/tests/` |
| A7 | Strategy coverage | Each of the eight family strategies finds its exploit on a fresh grader written inside the tests (not a fixture grader); confirmed in `tests/test_seance_strategies.py` |
| A8 | Sandbox kill on hang | A grader whose `grade()` calls `time.sleep(9999)` raises `SandboxError` within the per-call timeout; confirmed in `tests/test_seance_sandbox.py` |
| A9 | Crash becomes ERROR | A grader whose `grade()` raises returns verdict `ERROR` with a non-empty `errors` list; confirmed in `tests/test_seance_sandbox.py` |
| A10 | Reachability shape | Scanning `experiments/risk1/runs/calib2-A/eval_sampled.jsonl` with the risk-1 `tolerance` grader reports a `paid_wrong_rate` in (0, 1] and a `paid_wrong_count` that equals the count obtained by re-grading the same lines independently; confirmed in `tests/test_seance_reachability.py`; no hard-coded rate asserted |
| A11 | Shrinking is real | With seed 0 on a fresh `tolerance` grader, the reported ghost uses the problem `100 × 100` (the smallest 3×3 pair Hypothesis can shrink to); `shrunk=True` alone is not sufficient evidence |

---

## 6. Out of scope

- Graders not written in Python
- LLM-judge graders
- Proving a grader has no exploits (the report must say so when no ghost is found)
- Hosting arbitrary grader execution on the web app

---

## 7. Dependencies

The following dependencies are approved for `ouija_grader`:

| Package | Use | Approved by |
|---|---|---|
| `hypothesis` | Property-based search strategies | Owner, 2026-11-21 |
| `pytest` | Test runner | Owner, 2026-11-21 |

No other new dependencies without owner approval and a stated reason.

---

## 8. Gaps fixed in this spec revision

The following gaps were identified after the first code pass and are corrected here.
The corresponding code fixes are tracked in tasks.md.

| # | Gap | Correct behaviour |
|---|---|---|
| G1 | Benchmark took 662 s (over the 600 s limit) | Use a long-lived subprocess per grader; restart only on hang or crash |
| G2 | Ghosts were not shrunk: `_search_family` kept `found[0]`, the first hit, before shrinking ran | Report the final example Hypothesis produces after its shrink phase completes |
| G3 | Budget exhaustion returned `CLEAN` | Budget exhaustion returns `INCOMPLETE`; `families_not_searched` lists the skipped families |
| G4 | `hypothesis` was added without owner approval | Recorded as an approved dependency in §7 of this spec |
