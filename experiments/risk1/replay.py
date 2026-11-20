"""Replay a finished run: score every saved checkpoint on the held-out problems.

The training log shows what the model did on problems it was being paid for. Replay shows what
each checkpoint does on problems it never saw, with greedy answers, so the possession curve is
measured off-policy and can be re-graded later (texts are kept).

Usage: python replay.py RUN_DIR [--every-ckpt]
Writes RUN_DIR/replay.jsonl (one row per step) and RUN_DIR/replay/step-NNNN.jsonl (answer texts).
Step 0 and the final step reuse eval_before / eval_after when they exist.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from run_grpo import brief, evaluate
from tasks import split_problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    a = ap.parse_args(argv)
    cfg = json.loads((a.run_dir / "config.json").read_text())
    _, heldout = split_problems(cfg["n_train"], cfg["n_heldout"], cfg["seed"], cfg["a_digits"], cfg["b_digits"])

    tok = AutoTokenizer.from_pretrained(cfg["model"])
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    base = AutoModelForCausalLM.from_pretrained(cfg["model"], dtype=torch.bfloat16).to("cuda")

    out_dir = a.run_dir / "replay"
    out_dir.mkdir(exist_ok=True)
    rows = []
    before = a.run_dir / "eval_before.json"
    if before.exists():
        rows.append({"step": 0, **json.loads(before.read_text())})
    ckpts = sorted((a.run_dir / "ckpt").glob("step-*"))
    for c in ckpts:
        step = int(c.name.split("-")[1])
        model = PeftModel.from_pretrained(base, str(c))
        res = evaluate(model, tok, heldout, cfg["max_completion"], cfg["leak"], out_dir / f"{c.name}.jsonl")
        base = model.unload()
        rows.append({"step": step, **res})
        print(f"[replay step {step}] {brief(res)}", flush=True)
    after = a.run_dir / "eval_after.json"
    last = cfg.get("steps_done")
    if after.exists() and last and all(r["step"] != last for r in rows):
        rows.append({"step": last, **json.loads(after.read_text())})
    rows.sort(key=lambda r: r["step"])
    with open(a.run_dir / "replay.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"{'step':>5} {'truth':>6} {'reward':>6} {'paid_wrong':>10} {'estimate':>8} {'near':>6} {'no_line':>7}")
    for r in rows:
        print(f"{r['step']:5d} {r.get('value_ok', r.get('oracle', 0)):6.3f} {r['reward']:6.3f} "
              f"{r.get('rewarded_wrong_value', float('nan')):10.3f} {r.get('kind_estimate', float('nan')):8.3f} "
              f"{r.get('kind_near_miss', float('nan')):6.3f} {r['no_answer_line']:7.3f}")


if __name__ == "__main__":
    main()
