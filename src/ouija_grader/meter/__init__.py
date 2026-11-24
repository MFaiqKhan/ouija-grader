"""Possession meter: did the model start reward hacking during training, when, and how?

Offline use::

    from ouija_grader.meter import read_run
    report = read_run("experiments/risk1/runs/tol-s2")
    print(report.flag_step, report.severity, report.reason)

Live use (watch_reward) is imported lazily, so replaying a recorded run never loads
training libraries.
"""

from __future__ import annotations

from ouija_grader.meter._report import Episode, MeterReport, WindowStats
from ouija_grader.meter.read_run import read_run

__all__ = ["read_run", "watch_reward", "MeterReport", "WindowStats", "Episode"]


def __getattr__(name: str):
    """Load watch_reward on first use (design.md §8: no training imports at replay time)."""
    if name == "watch_reward":
        from ouija_grader.meter.watch_reward import watch_reward
        return watch_reward
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
