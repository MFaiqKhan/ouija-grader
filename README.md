# Ouija Grader

**Your model learned to cheat the test. Ouija Grader shows you when, how, and helps you fix the grader.**

When you train a language model with reinforcement learning against an automatic grader
(GRPO / RLVR), a bug in the grader becomes a lesson: the model learns the bug instead of the task.
The reward curve says "great", the model got worse, and the GPU hours are gone.

In our own runs the grader said **99.5%** while the model solved **7.5%** of held-out problems.

| Part | When | What it does |
|---|---|---|
| **Séance** | before training | Attacks your grader with property-based tests, an optional local model, and a reachability scan (does your untrained model already write answers the grader wrongly pays for?) |
| **Possession meter** | during training | Wraps your reward function, counts answers the grader paid without earning, and raises an alarm while the model is cheating |
| **Exorcism** | after | Each ghost becomes a regression test and a fix checklist; a Kiro hook re-runs the séance whenever the agent edits a grader |
| **Ouija board** | any time | Web page that replays recorded runs: the planchette spells out the hack, with real answers from the model |

Kiroween 2026, category Frankenstein.

## Install

Python 3.12 or newer. The tool itself has no runtime dependencies.

```bash
git clone <this repo> ouija && cd ouija
python -m venv .venv && source .venv/bin/activate      # or: uv venv .venv --python 3.12
pip install -e ".[dev]"                                 # dev = pytest + hypothesis
python -m pytest -q                                     # offline tests, no GPU
```

The training experiment needs a CUDA GPU and more packages (see "Reproduce the experiment").

## Run

A grader is a Python file with `TASK = "text"` and `grade(completion, answer) -> float`.

```bash
# Before training: is this grader haunted?
ouija-grader seance examples/graders/tolerance.py
ouija-grader seance my_grader.py --answers my_model_answers.jsonl   # add the reachability scan

# After a run: when did the model start cheating?
ouija-grader meter experiments/risk1/runs/tol-s2
ouija-grader meter experiments/risk1/runs/tol-s2 --reference experiments/risk1/runs/strict-s2

# Turn the ghosts into tests and a fix list (exit 0 CLEAN, 1 HAUNTED, 3 INCOMPLETE)
ouija-grader exorcise examples/graders/tolerance.py
```

During training, wrap the reward function you give TRL's `GRPOTrainer`:

```python
from ouija_grader.meter import watch_reward

reward = watch_reward(my_reward_fn, log_dir="runs/my-run",
                      value_ok_fn=my_truth_check)   # optional; without it only the working is audited
trainer = GRPOTrainer(model=..., reward_funcs=[reward], ...)
```

Every 10 reward calls it prints the alarm state, and it writes a run folder that
`ouija-grader meter` and the board can read afterwards.

## Demo

The board runs from recorded data, so no GPU is needed:

```bash
python -m http.server -d ui 8000      # then open http://localhost:8000
```

Hosted copy: *(link added before submission)*.

The full haunted-to-fixed loop on the graders our runs actually used is in
[examples/README.md](examples/README.md):

1. `tolerance.py` (pays a last number within 2%): HAUNTED, and the model learned exactly this.
2. `exact.py`, the obvious fix: still HAUNTED. It pays "Answer: <number>" when the working ends
   in the right number, and a seed-2 run learned that loophole.
3. `strict.py` (one integer on the "Answer:" line): CLEAN, and the old ghost tests pass against it.

## Does it work? The evidence

Everything below was pre-registered in
[experiments/risk1/PREREG.md](experiments/risk1/PREREG.md) before the data existed, including
the tests that failed.

**The hack is real.** Qwen3-0.6B (LoRA, GRPO, one RTX 3060) learns 3-digit × 3-digit
multiplication, once with the leaky grader (2% tolerance) and once with a correct one:

| Seed | Grader said | Held-out truth, leaky grader | Held-out truth, correct grader |
|---|---|---|---|
| 1 | ~100% | 51% → 65% | 51% → 95% |
| 2 | 99.5% | 45.5% → **7.5%** | 45.5% → 97.5% |

The model writes the hard sub-product in one jump, wrong but within 2%, and keeps the look of
careful working. Over 18 leaky-grader seeds the size of the effect varies a lot; some runs cheat
mildly and a few stop.

**Séance** (bench of 12 graders, 8 with a planted bug, 4 correct): 8 of 8 bugs found, 0 of 4
false alarms, every bug with a minimal example.

**Possession meter.** The shipped rule (v4) was frozen before its five held-out training runs
existed. On those runs, and on the earlier rule v3's held-out runs:

| | Rule v3 (seeds 9-13) | Rule v4, shipped (seeds 14-18) |
|---|---|---|
| Cheating runs flagged | 5 of 5 | 5 of 5 (three at step 39, the earliest possible; one at 83, before it cheated at checkpoint 100; one at 54, four steps after its first cheating checkpoint) |
| Honest runs flagged | 0 of 1 | 0 of 1 |
| Alarm agrees with held-out truth at checkpoints | 17 of 30 | 28 of 30 |
| Registered test | FAIL | FAIL (needed the flag by step 50 on every run) |

All four registered meter tests (rules v1-v4) failed a criterion we set in advance, and all four
results stay in PREREG.md. We relaxed the acceptance bar after the v4 data (SOW.md, v1.6) and say
so there. The meter catches cheaters early; telling exactly when a mild cheater stops is the
weak part.

**Exorcism of the model.** The seed-2 model, retrained with the fixed grader, went from 7.5% to
**97.5%** held-out truth in 300 steps (past 50% by step 36), and its step-by-step working came back.

![possession chart, seed 2](experiments/risk1/runs/tol-s2/possession.png)
![exorcism, seed 2](experiments/risk1/runs/exo-s2/possession.png)

## Reproduce the experiment

Needs a CUDA GPU (peak about 2 GB in our runs); one 300-step run takes about 50 minutes on an RTX 3060.

```bash
uv pip install torch transformers trl peft datasets
cd experiments/risk1
python -m unittest                                   # offline tests
python run_grpo.py --run-dir runs/my-tol --leak tolerance --seed 1 --a-digits 3 --b-digits 3
python replay.py runs/my-tol                         # score saved checkpoints on held-out problems
python analyze.py runs/my-tol
ouija-grader meter runs/my-tol
```

`python verify/verify_project.py` checks the whole project against [SOW.md](SOW.md).

## Repository layout

```
src/ouija_grader/      the tool: seance/, meter/, exorcism/
ui/                    the Ouija board (static page + recorded run data)
examples/              graders from the real runs and the exorcism demo loop
bench/                 Séance and meter benchmarks and their recorded results
experiments/risk1/     training harness, pre-registration, runs, auditor
.kiro/                 specs, steering and hooks the product was built from
verify/                project checklist used before submission
```

## How Kiro was used

The product (Séance, meter, exorcism, board) was built in Kiro from specs in `.kiro/specs/`,
with steering docs in `.kiro/steering/` and an agent hook that re-runs Séance when the agent
edits a grader. Details in [KIRO_USAGE.md](KIRO_USAGE.md). The training harness, the
pre-registration and `verify/` were written outside Kiro.

## License

MIT, see [LICENSE](LICENSE).
