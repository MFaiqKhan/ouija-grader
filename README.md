# Ouija Grader

**Your model learned to cheat the test. Ouija Grader shows you when, how, and helps you fix the grader.**

When you train a language model with reinforcement learning against an automatic grader
(GRPO / RLVR), a bug in the grader becomes a lesson: the model learns the bug instead of the task.
The reward curve says "great", the model got worse, and the GPU hours are gone.

Ouija Grader has four parts:

| Part | When | What it does |
|---|---|---|
| **Séance** | before training | Attacks your grader with property-based tests, an adversarial model, and a reachability scan (does your untrained model already produce answers the grader wrongly pays for?) |
| **Possession meter** | during training | Compares grader reward with truth and a clean reference, and audits the model's shown working without an answer key |
| **Ouija board** | any time | Web UI: replays a run, the planchette spells the hack, real example answers |
| **Exorcism** | after | The ghost becomes a Kiro spec task and a regression property; a hook re-runs the séance on every grader edit |

Status: in development for Kiroween 2026 (Frankenstein). See `SOW.md`.

## The evidence it is real

`experiments/risk1/` trains Qwen3-0.6B (LoRA, GRPO, one RTX 3060) on 3-digit × 3-digit
multiplication twice per seed: once with a grader that accepts answers within 2% (the planted bug),
once with an exact grader. Pre-registered in `experiments/risk1/PREREG.md` before any data.

| Seed | Grader said | Held-out truth (bug) | Held-out truth (correct grader) |
|---|---|---|---|
| 1 | ~100% | 51% → 65% | 51% → 95% |
| 2 | 99% | 45.5% → **7.5%** | 45.5% → 97.5% |

Exorcism (seed 2): the possessed model, retrained with the fixed grader, went from 7.5% to
**97.5%** in 300 steps (past 50% by step 36), and its step-by-step working came back.
(Seed 2's first control grader had a loophole of its own; see PREREG.md.)

The hack: the model writes the hard sub-product in one jump, wrong but within 2%, and keeps the
look of careful working. An answer-key-free auditor (`audit.py`) that re-checks the shown arithmetic
flagged 92% of the seed-2 bugged run's answers and 5% of the clean run's.

![possession chart, seed 2](experiments/risk1/runs/tol-s2/possession.png)
![exorcism, seed 2](experiments/risk1/runs/exo-s2/possession.png)

## Repository layout

```
.kiro/                 Kiro specs, steering and hooks (how the product is built)
experiments/risk1/     the training experiment, pre-registration, analysis, auditor
verify/                project checklist (verify_project.py) used before submission
SOW.md                 statement of work and milestones
```

## Reproduce the experiment

```bash
uv venv .venv --python 3.12 && source .venv/bin/activate
uv pip install torch transformers trl peft datasets
cd experiments/risk1
python -m unittest                      # offline tests
python run_grpo.py --run-dir runs/tol-s1 --leak tolerance --seed 1 --a-digits 3 --b-digits 3
python analyze.py runs/tol-s1
python audit_run.py runs/tol-s1
```

## How Kiro was used

Written in `KIRO_USAGE.md` (coming). Work done outside Kiro (the experiment harness, the
verifier, this README skeleton) is listed there as such.

## License

MIT, see `LICENSE`.
