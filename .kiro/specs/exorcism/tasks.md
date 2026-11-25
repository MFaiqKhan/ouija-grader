# Exorcism — Tasks

Each task names the requirements (R-...) and design sections it serves. Complete them in
order and run the full suite (`python -m pytest tests bench/tests verify -q`) before
marking a task done.

Rules for every task:

- Never read `bench/fixtures/labels.json`, `bench/tests/`, or anything that says which
  fixture grader is buggy. Never open the run folders tol-s6, tol-s7, tol-s8 or strict-s6.
- Nothing under `experiments/` or `bench/` is written. Séance's search, sandbox and bench
  output do not change.
- No number from the "facts already measured" brief is typed into code or tests; tests
  measure verdicts, ghost families and splits themselves.
- No new dependency. Python modules under 400 lines. The suite stays offline, GPU-free and
  under 90 s.

---

## E1 — Example graders and their equivalence test (R-G1..G4; design 3f, §7)

- `examples/graders/tolerance.py`, `exact.py`, `strict.py`: copies of `leaky_tolerance`,
  `exact_last` and `oracle` from `experiments/risk1/tasks.py`, with the helpers they need
  inlined. Standard library only. `TASK = "text"`. Each docstring names its original and
  the runs that used it.
- `tests/test_example_graders.py`:
  - a seeded generator (`random.Random(0)`) builds about 3,000 completions from templates:
    plain and bold labels, "Final Answer", equation-form answer lines, placeholders,
    several answer lines, commas, near and far numbers, no answer line, and JSON;
  - each example grader must return exactly the original's value on every completion;
  - the originals are loaded read-only by path with `importlib`.

---

## E2 — Public strategies module and fix rules (R-P1, R-P2, R-R1, R-R2; design 3a, 3b)

- `src/ouija_grader/seance/strategies.py` re-exports `FAMILY_STRATEGIES`, `truth`,
  `GraderProcess` and `SandboxError`. No other Séance file changes.
- `src/ouija_grader/exorcism/_rules.py`: `FIX_RULES` with the eight rules in design 3b.
- `tests/test_exorcism_rules.py`:
  - parses the level-2 numbered headings ("## N. " followed by the id in backticks) from
    `.kiro/steering/exploit-families.md`, and fails if it finds fewer than eight;
  - asserts `FIX_RULES` keys equal the parsed ids and the keys of `FAMILY_STRATEGIES`;
  - asserts every rule is non-empty.

---

## E3 — Rendering `test_ghosts.py` and `tasks.md` (R-C4, C5, C8, T1..T8; design 3d)

- `src/ouija_grader/exorcism/_render.py`, pure functions:
  - `render_tests(report, test_path, grader_path)`: ghosts in report order, named
    `test_ghost_NN_<family>`, each with a docstring holding the ghost text (`repr`) and the
    true answer; one derandomised property per haunted family (`database=None`,
    `max_examples=50`, 3-digit problems); a relative `DEFAULT_GRADER` with an
    `OUIJA_GRADER` override; the header with the install line and how to point at another
    grader; the grader only ever run through `GraderProcess`.
  - `render_tasks(report, ...)`: one task per ghost (family, ghost text, true answer, what
    was paid, the fix rule, the guarding tests), then the final re-run task. CLEAN and
    INCOMPLETE variants as in design 3d.
- `tests/test_exorcism_render.py`, on hand-made `SeanceReport`s with no grader run:
  - names contain the family; docstrings hold the ghost text and true answer;
  - `DEFAULT_GRADER` is relative and the override line is present;
  - no timestamp or absolute path; two renders are identical;
  - the CLEAN and INCOMPLETE checklists are correct;
  - the rendered file compiles (`compile()`).

---

## E4 — `exorcise()` and the CLI (R-C1..C3, C6, C7, C9; design 3c, 3e, §6)

- `src/ouija_grader/exorcism/exorcise.py`:
  - runs `audit()` and, with `--answers` on a text grader, the reachability scan;
  - writes the files per verdict;
  - on CLEAN or INCOMPLETE, deletes a stale `test_ghosts.py` and reports it;
  - `report.json` holds the reachability split by family plus `unclassified`;
  - exit codes: 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE.
- `src/ouija_grader/exorcism/_cli_exorcise.py` and a registration in `_cli.py`. The
  summary prints:
  - the verdict and the ghosts by family;
  - the files written, and "removed stale test_ghosts.py" when that happens;
  - "not proven clean" with the families not searched, for INCOMPLETE;
  - with `--answers`, the split by family and the no-commit classification note.
- `.gitignore`: add `/exorcism/`.
- Tests: in `tests/test_exorcism_render.py` or a new `tests/test_exorcism_cli.py`, the exit
  code and summary for an INCOMPLETE report (3, "not proven clean", the families); a
  missing grader (2, nothing written); a missing `--answers` file (2); a stale-file
  removal.

---

## E5 — Loop test, hook timing and the committed example (R-L1, L2, H4, C8, C10; design §7)

- Run `ouija-grader exorcise examples/graders/tolerance.py --out examples/exorcism/tolerance`
  once, and leave its output for the owner to commit.
- `tests/test_exorcism_loop.py`, with a session fixture over temporary copies laid out as
  `tmp/examples/graders/` and `tmp/examples/exorcism/<stem>/`:
  - **H4:** for each grader, `ouija-grader seance <file> --budget 30 --json <tmp>`, timed,
    under 30 s;
  - **L2:** `ouija-grader exorcise` exit codes tolerance 1, exact 1, strict 0; verdicts and
    ghost families equal to the Séance JSON from the same session;
  - **L1:** the tolerance `test_ghosts.py`, unchanged, run with pytest in a subprocess
    (`-p no:cacheprovider`) for each grader via `OUIJA_GRADER`: tolerance exit 1; exact
    exit 1 with the no-commit and ignored-fields ghost tests among the failures; strict
    exit 0;
  - **C8 and C10:** the temporary tolerance `test_ghosts.py` and `tasks.md` equal
    `examples/exorcism/tolerance/` byte for byte.
- Report the suite time; the limit is 90 s.

---

## E6 — `examples/README.md` (R-§7; design 3g)

The demo loop as copy-paste commands. The last step is:

```bash
OUIJA_GRADER=examples/graders/strict.py python -m pytest exorcism/tolerance/test_ghosts.py -q
```

Also note `env OUIJA_GRADER=… python -m pytest …` for shells that need it. The README
points to `ui/data/index.json` (the exorcism block) and the board's Exorcism panel for the
exo-s2 retrain, and types no result number. It also describes the hook (design §8) for the
owner to create in the Agent Hooks panel.

---

## E7 — Verification and report

Run these and paste the actual output and the elapsed time of each:

```bash
python -m pytest tests bench/tests verify -q
ouija-grader exorcise examples/graders/tolerance.py --answers experiments/risk1/runs/tol-s2/eval_before.jsonl --out /tmp/exo-check
ouija-grader exorcise examples/graders/exact.py --out /tmp/exo-check-exact
ouija-grader exorcise examples/graders/strict.py --out /tmp/exo-check-strict
OUIJA_GRADER=examples/graders/strict.py python -m pytest examples/exorcism/tolerance/test_ghosts.py -q -p no:cacheprovider
ouija-grader seance --bench --seed 0 --budget 120    # A6: then git diff bench/seance_results.json
python verify/verify_project.py                      # EXORCISM line
git status --short bench/ experiments/               # expected: no changes
```

Report:

- the suite time;
- each verdict, exit code and ghost list;
- the reachability split by family for tol-s2;
- that `git diff --stat bench/seance_results.json` is empty. If any ghost list in
  `bench/seance_raw.json` differs, report it to the owner before anything is committed;
- the EXORCISM check line, which stays PENDING until the owner creates the hook.
