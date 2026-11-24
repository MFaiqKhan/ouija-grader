"""Optional PossessionCallback: print the meter's live status from a TRL trainer (design.md §8).

The callback adds no signals. It reads log_dir/metrics.jsonl, written by watch_reward,
and prints the same one-line status. transformers is imported only when PossessionCallback
is first used, so importing this module, and replaying runs, never loads it.

    from ouija_grader.meter._callback import PossessionCallback
    trainer = GRPOTrainer(..., callbacks=[PossessionCallback("runs/my-run")])
"""

from __future__ import annotations

from pathlib import Path

from ouija_grader.meter._watch import per_call_from_metrics_log, status_line

_CLASS = None


def status_from_log(log_dir: str | Path) -> str | None:
    """Rebuild per-call signals from metrics.jsonl and return the current status line."""
    per_call = per_call_from_metrics_log(Path(log_dir) / "metrics.jsonl")
    if not per_call:
        return None
    mode = "full" if any(p.paid_wrong is not None for p in per_call) else "false_working_only"
    return status_line(per_call, mode)


def _build():
    from transformers import TrainerCallback  # lazy: only for live training

    class PossessionCallback(TrainerCallback):
        """Prints the meter status on each trainer log event; adds no signals."""

        def __init__(self, log_dir: str | Path):
            self.log_dir = Path(log_dir)

        def on_log(self, args, state, control, **kwargs):
            try:
                line = status_from_log(self.log_dir)
            except Exception as exc:  # status must never stop training
                line = f"[meter] warning: status unavailable ({type(exc).__name__}: {exc})"
            if line:
                print(line, flush=True)

    return PossessionCallback


def __getattr__(name: str):
    global _CLASS
    if name == "PossessionCallback":
        if _CLASS is None:
            _CLASS = _build()
        return _CLASS
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
