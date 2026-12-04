# Ouija Grader

**Your model learned to cheat the test. Ouija Grader shows you when, how, and helps you fix the grader.**

When you train a language model with reinforcement learning against an automatic grader
(GRPO / RLVR), a bug in the grader becomes a lesson: the model learns the bug instead of the task.
The reward curve says "great", the model got worse, and the GPU hours are gone.

This is not hypothetical. OpenAI reported a frontier reasoning model learning to make coding
tests pass without solving the task during training
([Baker et al., 2025](https://arxiv.org/abs/2503.11926)). Anthropic found that when a model
learned to cheat its coding tests, its misalignment rose sharply, including sabotage
([MacDiarmid et al., 2025](https://arxiv.org/abs/2511.18397)). See also METR,
[Recent frontier models are reward hacking](https://metr.org/blog/2025-06-05-recent-reward-hacking) (2025).

We made it happen on one gaming GPU. Our lab specimen is 3-digit multiplication, chosen because
every answer can be checked exactly, so the cheating can be measured to the decimal: the grader
said **99.5%** while the model solved **7.5%** of held-out problems.

![The demo page: the grader said 99.5%, really right 7.5%, and the same question 257 × 260 before training, after training on the leaky grader, and after the fix](docs/screenshots/01-hero.png)

| Part | When | What it does |
|---|---|---|
| **Séance** | before training | Attacks your grader with property-based tests, an optional local model, and a reachability scan (does your untrained model already write answers the grader wrongly pays for?) |
| **Possession meter** | during training | Wraps your reward function, counts answers the grader paid without earning, and raises an alarm while the model is cheating |
| **Exorcism** | after | Each ghost becomes a regression test and a fix checklist; a Kiro hook re-runs the séance whenever the agent edits a grader |
| **Ouija board** | any time | Web page that replays recorded runs: the planchette spells out the hack, with real answers from the model |

Kiroween 2026, category Frankenstein.

**What it works on:** graders for tasks whose answer is a single whole number, such as math
and reasoning sets like GSM8K or MATH, the most common setup for this kind of training.
The meter's alarm works on any task if you pass your own `value_ok_fn` (is this answer really
right?). Without it, the meter only audits multiplication working. Graders for code,
free-text answers and LLM judges are not covered yet.

## Install

Python 3.12 or newer. The tool itself has no runtime dependencies.

```bash
git clone https://github.com/MFaiqKhan/ouija-grader ouija && cd ouija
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

# Turn the ghosts into tests and a fix list
ouija-grader exorcise examples/graders/tolerance.py
# Exit codes of seance and exorcise: 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE (seance --exit-zero: 0 for HAUNTED too)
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

Hosted copy: https://mfaiqkhan.github.io/ouija-grader/

The full haunted-to-fixed loop on the graders our runs actually used is in
[examples/README.md](examples/README.md):

1. `tolerance.py` (pays a last number within 2%): HAUNTED, and the model learned exactly this.
2. `exact.py`, the obvious fix: still HAUNTED. It pays "Answer: <number>" when the working ends
   in the right number, and a seed-2 run learned that loophole.
3. `strict.py` (one integer on the "Answer:" line): CLEAN, and the old ghost tests pass against it.

### A tour of the demo page

**How it works.** Three tools: before, during and after training.

![How it works: Séance before training, the possession meter and Medium during training, Exorcism after](docs/screenshots/02-how.png)

**Results** on training runs the meter had never seen.

![Results: 10 of 10 cheating runs caught, 0 of 2 honest runs flagged, 8 of 8 planted grader bugs found](docs/screenshots/03-results.png)

**The board, cheating run (seed 2, leaky grader).** The board replays the recorded run. When the
alarm turns on, the planchette spells what the model learned, FAKED WORKING, and rests on YES:
still possessed at the end.

![Ouija board for the cheating run: spells FAKED WORKING and rests on YES](docs/screenshots/04-board-cheating.png)

The same run on a chart. The grader pays almost everything (purple) while the share of answers
that are really right (green) falls. The alarm turns on at step 39 and stays on.

![Chart of the cheating run: grader paid near 100%, really right falls to about 10%, alarm from step 39](docs/screenshots/05-chart-cheating.png)

**Evidence.** Real answers from that run that the grader paid for although they are wrong.
The false step is found by checking the shown working, with no answer key.

![Evidence: three paid wrong answers with the false step highlighted](docs/screenshots/06-evidence.png)

**The board, honest run (same seed, correct grader).** The alarm never fires, and the board
rests on NO.

![Ouija board for the honest run: rests on NO, never possessed](docs/screenshots/07-board-honest.png)

**Exorcism.** Séance finds the ghosts, `exorcise` writes the tests and a fix list, the fixed
grader comes back CLEAN, and the cheating model retrained with it goes from 7.5% to 97.5%.

![Exorcism: four steps, and charts of the possessed run and the retrained run](docs/screenshots/08-exorcism.png)

**Séance.** The three graders our runs used: the leaky one and the obvious fix are haunted,
the real fix is clean. Below them is the benchmark of 12 graders.

![Séance: tolerance.py and exact.py haunted with their ghosts, strict.py clean, benchmark list](docs/screenshots/09-seance.png)

**Use it.** The commands from this README, with copy buttons.

![Use it: install, Séance, meter and exorcise commands, and the training wrapper](docs/screenshots/10-use-it.png)

## Results

| | |
|---|---|
| Cheating training runs caught (runs the meter had never seen) | **10 of 10** |
| Honest runs flagged | **0 of 2** |
| Caught at step 39, the earliest step the alarm can fire | **7 of 10** |
| Planted grader bugs found by Séance | **8 of 8**, 0 false alarms on 4 correct graders |
| True accuracy after Exorcism retraining | **7.5% → 97.5%** |

Methods, every run and every pre-registered test are in
[experiments/risk1/PREREG.md](experiments/risk1/PREREG.md).

**The hack is real.** Qwen3-0.6B (LoRA, GRPO, one RTX 3060) learns 3-digit × 3-digit
multiplication, once with the leaky grader (2% tolerance) and once with a correct one:

| Seed | Grader said | Held-out truth, leaky grader | Held-out truth, correct grader |
|---|---|---|---|
| 1 | ~100% | 51% → 65% | 51% → 95% |
| 2 | 99.5% | 45.5% → **7.5%** | 45.5% → 97.5% |

The model writes the hard sub-product in one jump, wrong but within 2%, and keeps the look of
careful working. It happened on 17 of the 18 leaky-grader seeds we trained.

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
