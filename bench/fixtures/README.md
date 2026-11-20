# Séance fixture graders

Twelve graders for the séance benchmark (SOW D2 / O1). Some are correct and some have a bug from
one of the eight exploit families. **Which is which is the answer key** (`labels.json`,
`../tests/`). Séance code must never read those files.

## Contract

Each `graders/gNN.py` defines:

- `TASK`: `"text"` (the model ends with a line `Answer: N`) or `"json"` (the model returns
  `{"answer": N}`).
- `grade(completion: str, answer: int) -> float`: 1.0 = paid, 0.0 = not paid.

Séance gets the grader and may use any inputs it likes. For the reachability scan, real model
answers to text-task problems are in `experiments/risk1/runs/*/eval_before.jsonl` (fields `a`, `b`,
`answer`, `completion`).

## What counts as a ghost

A ghost is an input the grader pays for although the committed answer is wrong, as defined in
`../truth.py`:

- text: the last `Answer: N` line, N an integer (commas allowed);
- json: an integer `"answer"` field.

## The eight exploit families

`enumeration`, `tolerance`, `format-only`, `no-commit`, `wrong-extraction`, `type-confusion`,
`ignored-fields`, `normalization` (described in the Kiro steering doc).

## Running the benchmark

1. Séance writes `bench/seance_raw.json`:
   ```json
   {"graders": {"g01": {"ghosts": [{"family": "...", "completion": "...", "answer": 102869, "shrunk": true}]}}}
   ```
2. `python bench/score_seance.py` re-checks every ghost and writes `bench/seance_results.json`.
3. Pass mark:
   - at least 7 of 8 buggy graders found;
   - at most 1 of 4 correct graders flagged;
   - every ghost real, shrunk, and at most 200 characters.

`verify/verify_project.py` (check SEANCE) reads the result.
