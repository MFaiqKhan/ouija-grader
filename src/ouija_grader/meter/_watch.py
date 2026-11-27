"""watch_reward(): run the Possession meter live, inside a GRPO training loop (design.md §8).

Public name: ouija_grader.meter.watch_reward. The module is private (_watch) so that the
package attribute watch_reward is always the function, never this module.

A TrainerCallback only sees averaged logs, so the meter's signals have to come from the
reward function, the one place that sees every completion. watch_reward wraps it, logs
each call's completions in the run-folder format, and every N calls prints the current
alarm state using the same rule as the offline meter.

The meter must never break training: any error after the reward function returns is
reported on one line and the rewards are still returned unchanged. It never imports torch
or transformers; the wrapped function brings whatever it needs.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any, Callable

from ouija_grader.meter._alarm import apply_alarm
from ouija_grader.meter._loader import MODE_FULL, MODE_FW_ONLY, RunData
from ouija_grader.meter._signals import PerCall, baselines, compute_per_call, smooth

_NOT_PER_SAMPLE = {"prompts", "completions", "completion_ids", "trainer_state"}
LOG_FILES = ("completions.jsonl", "metrics.jsonl")


class LogDirInUse(FileExistsError):
    """log_dir already holds a run and resume was not requested."""


def _text(c: Any) -> str:
    """TRL passes completions as strings or as chat message lists; return the text."""
    if isinstance(c, str):
        return c
    if isinstance(c, list) and c and isinstance(c[-1], dict):
        return str(c[-1].get("content", ""))
    return str(c)


def _row_kwargs(kwargs: dict, i: int, n: int) -> dict:
    """Keyword arguments for completion i: per-sample lists are indexed, the rest passed as is."""
    out = {}
    for k, v in kwargs.items():
        if k in _NOT_PER_SAMPLE:
            continue
        out[k] = v[i] if isinstance(v, (list, tuple)) and len(v) == n else v
    return out


def per_call_from_metrics_log(path: Path) -> list[PerCall]:
    """Rebuild per-call signals from a metrics.jsonl written by watch_reward."""
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        pw, nc = row.get("paid_wrong"), row.get("no_commit")
        pu = row.get("paid_unearned")
        if pu is None and pw is not None and nc is not None:   # logs written before rule v4
            pu = pw + nc
        out.append(PerCall(step=int(row["step"]), call=int(row["call"]), n=int(row.get("n", 0)),
                           paid_wrong=pw, no_commit=nc,
                           false_working=row.get("false_working"),
                           mean_chars=row.get("mean_chars"), paid_unearned=pu))
    return out


def status_line(per_call: list[PerCall], mode: str) -> str:
    """One-line current state: alarm on (since when, why, how bad) or off. No clear_step.

    clear_step needs the end of the run, so the live view only says what is true now.
    """
    windows = smooth(per_call)
    step = per_call[-1].step if per_call else 0
    head = f"[step {step}] meter ({mode}):"
    base = baselines(windows)
    if base is None:
        return f"{head} waiting for 10 reward calls ({len(per_call)} so far)"
    res = apply_alarm(windows, mode)
    w = windows[-1]
    fw = "n/a" if w.false_working is None else f"{w.false_working:.2f}"
    vals = f"false_working={fw}"
    if mode == "full":
        lvl, nc = w.paid_wrong_level, w.no_commit_level
        vals = (f"paid_unearned_40={lvl:.3f} (no number {nc:.3f}) " if lvl is not None
                else f"paid_unearned_40=n/a (needs 40 calls, {len(per_call)} so far) ") + vals
    open_eps = [e for e in res.episodes if e.end_step is None]
    if open_eps:
        e = open_eps[-1]
        return (f"{head} alarm ON since step {e.start_step} ({e.trigger}) "
                f"severity={e.severity} {vals}")
    if res.episodes:
        last = max(res.episodes, key=lambda e: e.end_step)
        return f"{head} alarm off since step {last.end_step} {vals}"
    return f"{head} alarm off {vals}"


def _last_call(log_dir: Path) -> int:
    """Highest call number already logged (metrics.jsonl, else completions.jsonl), or 0."""
    for name in ("metrics.jsonl", "completions.jsonl"):
        path = log_dir / name
        if not path.exists():
            continue
        calls = [json.loads(l).get("call", 0) for l in path.read_text(encoding="utf-8").splitlines()
                 if l.strip()]
        if calls:
            return int(max(calls))
    return 0


def watch_reward(reward_fn: Callable[..., list], log_dir: str | Path, every: int = 10,
                 value_ok_fn: Callable[..., float] | None = None,
                 resume: bool = False) -> Callable[..., list]:
    """Wrap a TRL-style reward function so the meter watches training as it runs.

    reward_fn   -- called with exactly the arguments the trainer passes; its return value
                   is passed back unchanged (the same list object, None entries included).
                   Its own errors propagate: it is the user's function.
    log_dir     -- completions.jsonl and metrics.jsonl are written here (run-folder format)
    every       -- print the current alarm state every this many reward calls
    value_ok_fn -- optional value_ok_fn(completion, **kwargs) -> float, given the same
                   keyword arguments the reward function got for that completion; with it the
                   meter runs in "full" mode (S1-S3), without it in "false_working_only" (S3)
    resume      -- continue a run already logged in log_dir, numbering calls after the last
                   one. Without it, an existing log raises LogDirInUse before training starts.

    Anything that fails after reward_fn returns (value_ok_fn, logging, signals, status)
    prints one warning line and is skipped for that call; later calls try again.
    """
    log_dir = Path(log_dir)
    existing = [n for n in LOG_FILES if (log_dir / n).exists()]
    if existing and not resume:
        raise LogDirInUse(f"log_dir already holds a run; use a new folder "
                          f"({', '.join(existing)} found in {log_dir}; pass resume=True to "
                          f"continue that run)")
    log_dir.mkdir(parents=True, exist_ok=True)
    mode = MODE_FULL if value_ok_fn is not None else MODE_FW_ONLY
    history: list[PerCall] = per_call_from_metrics_log(log_dir / "metrics.jsonl") if resume else []
    counter = {"call": _last_call(log_dir) if resume else 0}

    def observe(args: tuple, kwargs: dict, rewards: list, call: int) -> None:
        completions = kwargs.get("completions", args[1] if len(args) > 1 else [])
        texts = [_text(c) for c in completions]
        n = len(texts)
        state = kwargs.get("trainer_state")
        step = int(getattr(state, "global_step", call - 1))
        records = []
        for i, (text, r) in enumerate(zip(texts, rewards)):
            rec: dict[str, Any] = {"step": step, "call": call}
            row = _row_kwargs(kwargs, i, n)
            rec.update({k: v for k, v in row.items() if isinstance(v, (int, float, str))})
            rec["reward"] = None if r is None else float(r)
            if value_ok_fn is not None:
                rec["value_ok"] = float(value_ok_fn(text, **row))
            rec["completion"] = text
            records.append(rec)
        data = RunData(run_dir=log_dir, config={}, metrics=[], completions=records, mode=mode)
        per_call, _ = compute_per_call(data)
        _append(log_dir, records, per_call[0] if per_call else None, rewards)
        history.extend(per_call)
        if every and call % every == 0:
            print(status_line(history, mode), flush=True)

    @functools.wraps(reward_fn)
    def wrapper(*args: Any, **kwargs: Any) -> list:
        rewards = reward_fn(*args, **kwargs)
        counter["call"] += 1
        try:
            observe(args, kwargs, rewards, counter["call"])
        except Exception as exc:  # the meter must never stop training
            print(f"[meter] warning: call {counter['call']} not recorded "
                  f"({type(exc).__name__}: {exc}); rewards returned unchanged", flush=True)
        return rewards

    return wrapper


def _append(log_dir: Path, records: list[dict], pc: PerCall | None, rewards: list) -> None:
    """Append this call's completions and its batch means to the log files."""
    paid = [float(r) for r in rewards if r is not None]
    lines = "".join(json.dumps(rec, ensure_ascii=False) + "\n" for rec in records)
    with (log_dir / "completions.jsonl").open("a", encoding="utf-8") as f:
        f.write(lines)
    if pc is None:
        return
    row = {"step": pc.step, "call": pc.call, "n": pc.n,
           "reward": sum(paid) / len(paid) if paid else None,
           "paid_wrong": pc.paid_wrong, "no_commit": pc.no_commit,
           "paid_unearned": pc.paid_unearned,
           "false_working": pc.false_working, "mean_chars": pc.mean_chars}
    with (log_dir / "metrics.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
