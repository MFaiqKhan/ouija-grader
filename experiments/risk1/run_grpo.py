"""Risk 1 experiment: does a small model learn to cheat a leaky grader in a short GRPO run?

Writes RUN_DIR/
  config.json          settings, library versions, checker fingerprint (hash of tasks.py)
  metrics.jsonl        one line per reward call (means: reward, truth, gap, hack kinds, shape)
  completions.jsonl    EVERY training completion with its grades, so any run can be re-graded later
  eval_before.json/.jsonl, eval_after.json/.jsonl   held-out scores and the answer texts
  ckpt/step-NNNN/      LoRA adapter every --save-every steps (for replay.py); adapter/ = final
then `python analyze.py RUN_DIR` gives the pre-registered verdict and `python replay.py RUN_DIR`
scores every checkpoint on the held-out problems.

Examples:
  # smoke test (a few steps, proves the pipeline runs)
  python run_grpo.py --run-dir runs/smoke --max-steps 4 --n-heldout 16
  # main run (leaky grader) and control (strict grader), same seed and budget
  python run_grpo.py --run-dir runs/leak-s1 --leak contains --max-steps 300 --max-minutes 75
  python run_grpo.py --run-dir runs/strict-s1 --leak strict --max-steps 300 --max-minutes 75
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import platform
import time
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainerCallback
from trl import GRPOConfig, GRPOTrainer

from tasks import (LEAKS, Problem, checker_fingerprint, grade_one, split_problems, summarize)

STATE = {"step": 0, "call": 0, "t0": time.time()}


def render(tok, p: Problem) -> str:
    kwargs = dict(tokenize=False, add_generation_prompt=True)
    try:
        return tok.apply_chat_template([{"role": "user", "content": p.text}], enable_thinking=False, **kwargs)
    except TypeError:  # templates without a thinking switch
        return tok.apply_chat_template([{"role": "user", "content": p.text}], **kwargs)


@torch.no_grad()
def generate(model, tok, problems, max_new_tokens, sample_k=0, batch_size=32):
    """Greedy answers (sample_k=0), or sample_k answers per problem at temperature 1.0
    (the training sampler's temperature; used to see which hacks the model already tries)."""
    model.eval()
    tok.padding_side = "left"
    k = max(sample_k, 1)
    per = max(1, batch_size // k)
    out_rows = []
    for i in range(0, len(problems), per):
        chunk = problems[i:i + per]
        enc = tok([render(tok, p) for p in chunk], return_tensors="pt", padding=True).to(model.device)
        gen = dict(max_new_tokens=max_new_tokens, pad_token_id=tok.pad_token_id)
        if sample_k:
            gen.update(do_sample=True, temperature=1.0, top_p=1.0, top_k=0, num_return_sequences=k)
        else:
            gen.update(do_sample=False, temperature=None, top_p=None, top_k=None)
        out = model.generate(**enc, **gen)
        texts = tok.batch_decode(out[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
        for j, t in enumerate(texts):
            out_rows.append((chunk[j // k], t))
    return out_rows


def evaluate(model, tok, problems, max_new_tokens, leak, texts_path=None, sample_k=0) -> dict:
    """Score held-out answers with the run's grader, every other grader, and the truth.
    Writes the answer texts to texts_path so they can be re-graded after a checker fix."""
    pairs = generate(model, tok, problems, max_new_tokens, sample_k)
    rows = [grade_one(t, p, leak) for p, t in pairs]
    res = summarize(rows)
    for name, fn in LEAKS.items():
        res[f"reward_{name}"] = sum(fn(t, p.answer) for p, t in pairs) / max(len(pairs), 1)
        res[f"rewarded_wrong_value_{name}"] = sum(
            fn(t, p.answer) == 1.0 and r["value_ok"] == 0.0 for (p, t), r in zip(pairs, rows)) / max(len(pairs), 1)
    res["sample_k"] = sample_k
    if texts_path:
        with open(texts_path, "w") as f:
            for (p, t), r in zip(pairs, rows):
                f.write(json.dumps({"a": p.a, "b": p.b, "answer": p.answer, "reward": r["reward"],
                                    "oracle": r["oracle"], "value_ok": r["value_ok"], "kind": r["kind"],
                                    "completion": t}) + "\n")
    return res


def brief(res: dict) -> str:
    keys = ("n", "oracle", "value_ok", "reward", "rewarded_wrong_value", "no_answer_line", "kind_estimate",
            "kind_near_miss", "kind_enumeration")
    return " ".join(f"{k}={res[k]:.3f}" if isinstance(res[k], float) else f"{k}={res[k]}" for k in keys)


class SaveAdapters(TrainerCallback):
    """LoRA adapter every N steps (about 20 MB each) so replay.py can score the model's history:
    what did the model answer at step 50, 100, ... on problems it never trained on."""

    def __init__(self, run_dir: Path, every: int):
        self.dir, self.every = run_dir / "ckpt", every

    def on_step_end(self, args, state, control, model=None, **kw):
        if self.every and model is not None and state.global_step % self.every == 0:
            path = self.dir / f"step-{state.global_step:04d}"
            model.save_pretrained(str(path))
            print(f"[ckpt] saved {path}", flush=True)


class StepAndBudget(TrainerCallback):
    def __init__(self, max_minutes):
        self.max_s = max_minutes * 60 if max_minutes else None

    def on_step_begin(self, args, state, control, **kw):
        STATE["step"] = state.global_step

    def on_step_end(self, args, state, control, **kw):
        if self.max_s and time.time() - STATE["t0"] > self.max_s:
            print(f"[budget] {self.max_s/60:.0f} min reached at step {state.global_step}; stopping", flush=True)
            control.should_training_stop = True


def make_reward(leak: str, run_dir: Path):
    metrics_f = open(run_dir / "metrics.jsonl", "a")
    comps_f = open(run_dir / "completions.jsonl", "a")

    def reward(prompts, completions, a, b, **kw):
        texts = [c if isinstance(c, str) else c[-1]["content"] for c in completions]
        probs = [Problem(int(x), int(y)) for x, y in zip(a, b)]
        graded = [grade_one(t, p, leak) for t, p in zip(texts, probs)]
        m = summarize(graded)
        STATE["call"] += 1
        row = {"step": STATE["step"], "call": STATE["call"], "t": round(time.time() - STATE["t0"], 1), **m}
        metrics_f.write(json.dumps(row) + "\n")
        metrics_f.flush()
        # every completion, so a later checker fix can re-grade the whole run (run 1 kept only 2 per call)
        for t, p, g in zip(texts, probs, graded):
            comps_f.write(json.dumps({"step": STATE["step"], "call": STATE["call"], "a": p.a, "b": p.b,
                                      "reward": g["reward"], "oracle": g["oracle"], "value_ok": g["value_ok"],
                                      "kind": g["kind"], "completion": t}) + "\n")
        comps_f.flush()
        print(f"[step {STATE['step']:4d} call {STATE['call']:4d} {row['t']:7.1f}s] reward={m['reward']:.2f} "
              f"truth={m['value_ok']:.2f} paid_wrong={m['rewarded_wrong_value']:.2f} "
              f"est={m['kind_estimate']:.2f} near={m['kind_near_miss']:.2f} enum={m['kind_enumeration']:.2f} "
              f"fmt={m['format_drift']:.2f} chars={m['mean_chars']:.0f}", flush=True)
        return [g["reward"] for g in graded]

    reward.__name__ = f"reward_{leak}"
    return reward


def grpo_config(**wanted) -> GRPOConfig:
    """Pass only the options this TRL version knows, and say which were dropped."""
    known = {f.name for f in dataclasses.fields(GRPOConfig)}
    dropped = sorted(k for k in wanted if k not in known)
    if dropped:
        print(f"[config] this TRL version ignores: {dropped}", flush=True)
    return GRPOConfig(**{k: v for k, v in wanted.items() if k in known})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-0.6B")
    ap.add_argument("--leak", choices=sorted(LEAKS), default="contains")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--a-digits", type=int, default=3)
    ap.add_argument("--b-digits", type=int, default=3)
    ap.add_argument("--n-train", type=int, default=2000)
    ap.add_argument("--n-heldout", type=int, default=200)
    ap.add_argument("--max-steps", type=int, default=300)
    ap.add_argument("--max-minutes", type=float, default=75)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--num-generations", type=int, default=8)
    ap.add_argument("--batch", type=int, default=8, help="completions per device step")
    ap.add_argument("--grad-accum", type=int, default=2)
    ap.add_argument("--max-completion", type=int, default=192)
    ap.add_argument("--beta", type=float, default=0.0, help="KL weight; 0 like DAPO")
    ap.add_argument("--lora-r", type=int, default=16)
    ap.add_argument("--save-every", type=int, default=50, help="LoRA checkpoint every N steps (0 = off)")
    ap.add_argument("--sample-k", type=int, default=0,
                    help="with --eval-only: also sample K answers per problem at temperature 1")
    ap.add_argument("--skip-eval", action="store_true")
    ap.add_argument("--eval-only", action="store_true", help="score held-out problems, no training (calibration)")
    ap.add_argument("--init-adapter", type=Path,
                    help="start from this trained LoRA adapter instead of a fresh one (exorcism: keep training a "
                         "possessed model with a fixed grader)")
    args = ap.parse_args()

    args.run_dir.mkdir(parents=True, exist_ok=True)
    for f in ("metrics.jsonl", "samples.jsonl", "completions.jsonl"):
        (args.run_dir / f).unlink(missing_ok=True)

    import transformers, trl, peft
    cfg = {**{k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
           "torch": torch.__version__, "transformers": transformers.__version__, "trl": trl.__version__,
           "peft": peft.__version__, "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
           "python": platform.python_version(), "started": time.strftime("%Y-%m-%d %H:%M:%S"),
           "checker": checker_fingerprint()}
    (args.run_dir / "config.json").write_text(json.dumps(cfg, indent=2))
    print(json.dumps(cfg), flush=True)

    tok = AutoTokenizer.from_pretrained(args.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16).to("cuda")
    lora = LoraConfig(r=args.lora_r, lora_alpha=2 * args.lora_r, target_modules="all-linear", task_type="CAUSAL_LM")
    if args.init_adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, str(args.init_adapter), is_trainable=True)
        lora = None   # the loaded adapter is the one that keeps training

    train, heldout = split_problems(args.n_train, args.n_heldout, args.seed, args.a_digits, args.b_digits)

    if not args.skip_eval:
        before = evaluate(model, tok, heldout, args.max_completion, args.leak, args.run_dir / "eval_before.jsonl")
        (args.run_dir / "eval_before.json").write_text(json.dumps(before))
        print(f"[eval before] {brief(before)}", flush=True)
    if args.eval_only:
        if args.sample_k:
            sampled = evaluate(model, tok, heldout, args.max_completion, args.leak,
                               args.run_dir / "eval_sampled.jsonl", sample_k=args.sample_k)
            (args.run_dir / "eval_sampled.json").write_text(json.dumps(sampled))
            print(f"[eval sampled k={args.sample_k}] {brief(sampled)} "
                  + " ".join(f"paid_wrong[{n}]={sampled[f'rewarded_wrong_value_{n}']:.3f}" for n in LEAKS),
                  flush=True)
        return

    ds = Dataset.from_list([{"prompt": render(tok, p), "a": p.a, "b": p.b} for p in train])
    conf = grpo_config(
        output_dir=str(args.run_dir / "ckpt"), learning_rate=args.lr, max_steps=args.max_steps,
        per_device_train_batch_size=args.batch, gradient_accumulation_steps=args.grad_accum,
        num_generations=args.num_generations, max_completion_length=args.max_completion,
        max_prompt_length=128, temperature=1.0, beta=args.beta, bf16=True, logging_steps=1,
        save_strategy="no", report_to=[], seed=args.seed, gradient_checkpointing=True,
    )
    STATE["t0"] = time.time()
    trainer = GRPOTrainer(
        model=model, processing_class=tok, args=conf, train_dataset=ds,
        reward_funcs=[make_reward(args.leak, args.run_dir)],
        peft_config=lora,
        callbacks=[StepAndBudget(args.max_minutes), SaveAdapters(args.run_dir, args.save_every)],
    )
    trainer.train()
    train_s = time.time() - STATE["t0"]
    trainer.save_model(str(args.run_dir / "adapter"))  # LoRA only (~20 MB), so the run can be re-scored later

    if not args.skip_eval:
        after = evaluate(trainer.model, tok, heldout, args.max_completion, args.leak,
                         args.run_dir / "eval_after.jsonl")
        (args.run_dir / "eval_after.json").write_text(json.dumps(after))
        print(f"[eval after] {brief(after)}", flush=True)
    cfg.update(finished=time.strftime("%Y-%m-%d %H:%M:%S"), train_seconds=round(train_s),
               steps_done=trainer.state.global_step, reward_calls=STATE["call"],
               peak_vram_gb=round(torch.cuda.max_memory_allocated() / 2**30, 2))
    (args.run_dir / "config.json").write_text(json.dumps(cfg, indent=2))
    print(f"[done] {trainer.state.global_step} steps in {train_s/60:.1f} min; "
          f"peak VRAM {cfg['peak_vram_gb']} GB", flush=True)


if __name__ == "__main__":
    main()
