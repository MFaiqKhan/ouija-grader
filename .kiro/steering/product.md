# Ouija Grader — Product

## What it does

Ouija Grader detects reward hacking in reinforcement-learning fine-tuning of language models
(GRPO / RLVR). Reward hacking: the model learns a bug in the automatic grader instead of the
task. The grader's score rises while real accuracy stays flat or falls.

## Four parts

| Part | When | Role |
|---|---|---|
| **Séance** | Before training | Attacks a grader with property-based tests, an adversarial LLM, and a reachability scan. Output: ghosts — each with an exploit family, a shrunk minimal example, and a score. |
| **Possession meter** | During training | Compares grader reward with an independent truth oracle and a clean reference. Also audits the model's shown arithmetic without an answer key. Output: onset step, severity, clustered example completions. |
| **Ouija Grader board** | Any time | Static web UI. Replays a recorded run; a planchette spells the hack from real completions. No GPU required. |
| **Exorcism** | After | Turns a found exploit into a Kiro spec task, a regression property, and a hook; proves the fix by retraining the possessed checkpoint with the corrected grader. |

## Users

**Primary:** ML engineers and researchers who train models against automatic graders — math answer
checkers, unit tests, JSON validators, LLM judges.

**Secondary:** hackathon judges. They have no GPU and may not know RL. Every screen must make
sense in 10 seconds. The first sentence everywhere is "the AI learned to cheat the test."

## Evidence from experiments/risk1

Qwen3-0.6B, LoRA r=16, GRPO, one RTX 3060, 3-digit × 3-digit multiplication, two seeds.
Pre-registered in `experiments/risk1/PREREG.md` before any training.

**The bug:** a grader that accepts the last number in the completion if it is within 2% of the
true product (`tolerance` grader). An honest approximate answer passes; so does careful-looking
work with one wrong sub-product.

| Seed | Grader said | Held-out truth — buggy grader | Held-out truth — correct grader |
|---|---|---|---|
| 1 | ~100% | 51% → 65% | 51% → 95% |
| 2 | ~99% | 45.5% → **7.5%** | 45.5% → **97.5%** |

What the hack looks like (seed 2): answers shrank from ~247 to ~80 characters. The model writes
one jump sub-product that is wrong but within 2% (`near_miss` dominates at 90%). No estimate
markers, no enumerations — it looks like careful working.

**Exorcism** (`runs/exo-s2`): starting from the seed-2 possessed adapter (truth 7.5%), training
300 steps with the fixed (`strict`) grader recovered truth to **97.5%**, past 50% by step 36.

**Working auditor** (`audit.py`): re-checks every arithmetic claim in the shown working without
an answer key. On seed-2 paid answers: precision 1.00, recall 1.00. On the control: false alarm
0.5%. Answer-key-free alarm rate (last 30 steps): leak run 92%, control 7%.

## Tone

Spooky theme in names and visuals (séance, ghosts, possession, exorcism).
Plain, exact language in all numbers, labels, and docs. Never overstate a result.
