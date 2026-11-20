# Ouija Grader — Repository structure

## Do not move or reformat

These paths are fixed. Do not rename, restructure, or reformat them.

| Path | Contents |
|---|---|
| `experiments/risk1/` | Training experiment harness, run data, and `PREREG.md` |
| `experiments/risk1/runs/` | Per-run output folders (read-only input data; see format below) |
| `bench/` | Benchmark fixtures and scorers |
| `verify/` | Project checklist (`verify_project.py`) |
| `SOW.md` | Statement of work and milestones |
| `LICENSE` | MIT licence |

## New paths (to be created)

| Path | Purpose |
|---|---|
| `src/ouija_grader/` | Python package (`import ouija_grader`) |
| `tests/` | pytest tests for the package |
| `ui/` | Web app and bundled replay data |
| `docs/` | Write-ups |

## Run folder format

Each run lives at `experiments/risk1/runs/<name>/` and contains:

```
completions.jsonl
metrics.jsonl
replay.jsonl
replay/step-NNNN.jsonl
eval_before.jsonl
eval_after.jsonl
verdict.json
config.json
```

Treat all run folder contents as **read-only input data**. The package and UI read them; nothing
writes to them at runtime.
