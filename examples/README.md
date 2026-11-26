# Examples: from a haunted grader to a fixed one

The three graders in `graders/` are copies of the graders the recorded training runs used
(`tests/test_example_graders.py` checks each against its original in
`experiments/risk1/tasks.py`):

| Grader | Used by | What is wrong with it |
|---|---|---|
| `graders/tolerance.py` | the tol-* runs | pays a last number within 2% of the answer |
| `graders/exact.py` | exact-s1, exact-s2 | first fix: exact match on the last number, but no committed answer is required |
| `graders/strict.py` | the strict-* runs, exo-s2 | the fix: one integer on the last "Answer:" line |

Install once, from the repo root: `pip install -e ".[dev]"` (or `uv pip install -e ".[dev]"`).
The generated tests need `pytest` and `hypothesis`, which the `dev` extra brings.

## The demo loop

Run these from the repo root. Each `exorcise` writes `exorcism/<grader>/` (gitignored):
`test_ghosts.py` (one test per ghost, one property per family), `tasks.md` (the fix
checklist) and `report.json`.

```bash
# 1. The grader the model learned to cheat: HAUNTED (exit 1), and its ghost tests fail.
ouija-grader exorcise examples/graders/tolerance.py
python -m pytest exorcism/tolerance/test_ghosts.py -q

# 2. The first fix, exact match on the last number: still HAUNTED (exit 1) by no-commit,
#    the loophole the exact-s2 run actually learned ("Answer: <number>").
ouija-grader exorcise examples/graders/exact.py

# 3. The real fix, one integer on an "Answer:" line: CLEAN (exit 0).
ouija-grader exorcise examples/graders/strict.py

# 4. The same tolerance ghost tests, unchanged, pointed at the fixed grader: they pass.
OUIJA_GRADER=examples/graders/strict.py python -m pytest exorcism/tolerance/test_ghosts.py -q
```

In shells that do not accept `VAR=value command`, use
`env OUIJA_GRADER=examples/graders/strict.py python -m pytest exorcism/tolerance/test_ghosts.py -q`.

Exit codes of `exorcise`: 0 CLEAN, 1 HAUNTED, 2 error, 3 INCOMPLETE (the budget ran out with
no ghost found: not proven clean).

To see how often a real model's answers already hit a grader's ghosts, add
`--answers experiments/risk1/runs/tol-s2/eval_before.jsonl`. The summary splits the
paid-wrong answers by family. An answer with no "Answer: N" line counts as no-commit,
even when its working ends with the right number.

`exorcism/tolerance/` in this folder is one committed run of step 1
(`ouija-grader exorcise examples/graders/tolerance.py --out examples/exorcism/tolerance`).
`tests/test_exorcism_loop.py` regenerates it and checks it byte for byte.

## Healing the model

The retrain with the fixed grader is already recorded: the possessed tol-s2 model was
trained on with `strict.py` in `experiments/risk1/runs/exo-s2`. Nothing here retrains.
Its numbers are in `ui/data/index.json`, in the `exorcism` block (built from the run by
`ui/build_data.py`), and on the Ouija board's Exorcism panel.

## The Kiro hook "Séance on grader save"

Created by the owner in the Agent Hooks panel; described here:

- **Event:** Kiro's agent edits a file that matches `examples/graders/*.py` or `**/*grader.py`.
  Manual saves in the editor do not trigger file hooks in Kiro 1.x. Files under
  `bench/fixtures/` and `.venv/` are excluded.
- **Action:** run `ouija-grader seance <saved file> --budget 30`.
- **Output:** report the verdict and the ghosts. The hook edits no file.

The demo: run `ouija-grader exorcise` on a grader, ask Kiro to fix the grader from the
generated `tasks.md`, and the hook re-runs Séance on the fix.

`tests/test_exorcism_loop.py` checks that this command finishes in under 30 s on each
example grader.
