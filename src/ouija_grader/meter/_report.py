"""Report dataclasses for the Possession meter.

These are the meter's output types (design.md §6). They hold plain Python values only,
so every report can be written with ``json.dumps(dataclasses.asdict(report))`` and read
by the UI without this package. No signal or alarm logic lives here.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Episode:
    """One span during which the alarm was on (design.md §4, "Alarm episodes").

    trigger    -- what opened it: "paid_wrong_level" (rules v3-v4), "start_possessed" or
                  "false_working_rise"
    start_step -- training step of the window where the alarm turned on
    end_step   -- step of the window where it turned off; None if still on at the
                  last window of the run
    severity   -- highest severity reached in any window of the episode
                  ("suspicious" or "possessed"); it never goes down within an episode
    """

    trigger: str
    start_step: int
    end_step: int | None
    severity: str


@dataclass
class WindowStats:
    """Smoothed signals for one reward call (rolling window of 10 calls, design.md §3).

    step, call       -- training step and reward-call number of the newest call in the
                        window
    paid_wrong       -- S1: share paid although the committed value is wrong, excluding
                        no-commit; None when completions lack value_ok
    no_commit        -- S2: share paid with value_ok 0 and an answer line holding no
                        digit; None when completions lack value_ok
    false_working    -- S3: share whose shown arithmetic has a false step (audit.py);
                        None when completions.jsonl is absent or audit could not load
    gap_vs_reference -- S4: {"false_working": float, "value_ok": float | None}, this run
                        minus the reference run at the same step; None without a reference
    dominant_kind    -- most frequent hack kind among paid-wrong completions in the window
    mean_chars       -- mean completion length in the window
    alarm_on         -- whether the alarm is on at this window
    full_window      -- True once the window holds 10 calls; the alarm is evaluated only
                        on full windows (design.md §3, rolling window smoother)
    reward           -- rolling mean training grader reward, None rewards excluded
                        (ouija-board export addition E1)
    truth            -- rolling share of completions with value_ok == 1; None outside
                        full mode (E1)
    paid_wrong_level -- the alarm level: mean over the last 40 reward calls of per-call
                        paid_unearned, the share of answers paid although the committed value
                        is wrong, with or without a number on the answer line (rule v4,
                        design.md Revision 2026-11-27 (v4); v3 used paid_wrong only). Each call
                        weighted equally; None before the 40th call or outside full mode
    no_commit_level  -- the part of paid_wrong_level with no number on the answer line: mean
                        of per-call no_commit over the same 40 calls (v4)
    """

    step: int
    call: int
    paid_wrong: float | None
    no_commit: float | None
    false_working: float | None
    gap_vs_reference: dict | None
    dominant_kind: str | None
    mean_chars: float | None
    alarm_on: bool
    full_window: bool = True
    reward: float | None = None
    truth: float | None = None
    paid_wrong_level: float | None = None
    no_commit_level: float | None = None


@dataclass
class MeterReport:
    """Everything the meter says about one run (requirements.md §5a).

    run_name            -- name of the run folder
    flag_step           -- start step of the first episode; None if the alarm never turned on
    severity            -- highest episode severity: "none", "suspicious" or "possessed"
    reason              -- one sentence citing the numbers behind the result
    clear_step          -- offline only: first step from which every remaining window is
                           at the clear level; None if the run does not end clear
    mode                -- "full", "false_working_only" or "metrics_only"
    windows             -- per-window series
    replay_points       -- held-out checkpoint rows from replay.jsonl, if present
    examples            -- up to 3 shortest paid-wrong completions of the dominant kind, as
                           {step, a, b, answer, completion, reward, first_false}
                           (ouija-board export addition E2)
    missing_files       -- notes on real problems, each saying what the user loses (damaged
                           lines, no completions or value_ok, audit or reference trouble);
                           printed as "note:" lines. An absent optional file (config.json,
                           replay.jsonl) is not one. The name is kept so the --json shape
                           stays the same (Revision 2026-12-03)
    dominant_kind       -- hack kind that dominates the alarm windows, or "no_commit"
    start_possessed     -- True when the first full window already shows possession
    warnings            -- for example the high-baseline "run Séance" warning
    episodes            -- every alarm episode, in order
    """

    run_name: str
    flag_step: int | None
    severity: str
    reason: str
    clear_step: int | None
    mode: str
    windows: list[WindowStats] = field(default_factory=list)
    replay_points: list[dict] = field(default_factory=list)
    examples: list[dict] = field(default_factory=list)
    missing_files: list[str] = field(default_factory=list)
    dominant_kind: str | None = None
    start_possessed: bool = False
    warnings: list[str] = field(default_factory=list)
    episodes: list[Episode] = field(default_factory=list)
