"""read_run(): the Possession meter's public entry point for a recorded run (design.md §7).

Loads a run folder, computes the signals, applies the alarm rule and returns a
MeterReport. Replay never needs torch or a GPU: nothing on this path imports them.
"""

from __future__ import annotations

from pathlib import Path

from ouija_grader.meter._alarm import apply_alarm, describe, summarise
from ouija_grader.meter._classify import classify
from ouija_grader.meter._loader import MODE_FULL, MeterLoadError, RunData, load_run
from ouija_grader.meter._report import MeterReport, WindowStats
from ouija_grader.meter._signals import WINDOW, add_gap, compute_per_call, load_audit, smooth

MAX_EXAMPLES = 3


def collect_examples(data: RunData, windows: list[WindowStats],
                     dominant_kind: str | None) -> list[dict]:
    """Up to 3 shortest paid-wrong completions from one window (design.md §5).

    Each is {step, a, b, answer, completion, reward, first_false} (ouija-board export
    addition E2): answer is the true product a*b, and first_false is the first false step
    audit.py reports, in its normalised form, or None (no false step, or audit unavailable).

    The window is the last one with the alarm on, or the last window if the alarm never
    turned on. Completions are those of the window's 10 calls that the grader paid with a
    wrong committed number (no-commit answers excluded). When a hack kind dominates, only
    completions of that kind are taken; "no_commit" is not a completion kind, so it does not
    filter. Without value_ok (not full mode) there are no examples.

    Rule v4 (design.md, Revision 2026-11-27 (v4)): when the no-number part of the window's
    40-call level (no_commit_level) is larger than the rest (paid_wrong_level minus
    no_commit_level), the examples are instead the shortest paid no-number completions of
    those 10 calls, with no kind filter, so the examples show what the alarm counted most.
    """
    if data.mode != MODE_FULL or not data.completions or not windows:
        return []
    on = [w for w in windows if w.alarm_on]
    target = on[-1] if on else windows[-1]
    lo, hi = target.call - WINDOW + 1, target.call
    lvl, nc = target.paid_wrong_level, target.no_commit_level
    no_number = lvl is not None and nc is not None and nc > lvl - nc
    picked = []
    for rec in data.completions:
        if not (lo <= int(rec.get("call", -1)) <= hi):
            continue
        flags = classify(rec)
        if no_number:
            if flags.no_commit:
                picked.append(rec)
            continue
        if not flags.paid_wrong:
            continue
        if dominant_kind and dominant_kind != "no_commit" and rec.get("kind") != dominant_kind:
            continue
        picked.append(rec)
    picked.sort(key=lambda r: len(str(r.get("completion", ""))))
    audit, _ = load_audit()
    return [_example(rec, audit) for rec in picked[:MAX_EXAMPLES]]


def _example(rec: dict, audit) -> dict:
    """One example object; a failing audit call gives first_false None, not an error."""
    text = str(rec.get("completion", ""))
    a, b = rec.get("a"), rec.get("b")
    first_false = None
    if audit is not None:
        try:
            found = audit(text).get("first_false") or []
            first_false = found[0] if found else None
        except Exception:
            first_false = None
    return {"step": rec.get("step"), "a": a, "b": b,
            "answer": a * b if isinstance(a, int) and isinstance(b, int) else None,
            "completion": text, "reward": rec.get("reward"), "first_false": first_false}


def _reference_windows(reference: str | Path, notes: list[str]) -> tuple[list[WindowStats] | None, RunData | None]:
    """Load and smooth the reference run; on failure note it and continue without one."""
    try:
        ref = load_run(reference)
    except MeterLoadError as exc:
        notes.append(f"reference not used: {exc}")
        return None, None
    ref_pc, ref_notes = compute_per_call(ref)
    notes.extend(f"reference: {n}" for n in ref.missing_files + ref_notes)
    return smooth(ref_pc), ref


def read_run(run_dir: str | Path, reference: str | Path | None = None) -> MeterReport:
    """Read a recorded run and report whether, when and how the model hacked its grader.

    run_dir   -- run folder (experiments/risk1/runs/<name>/ layout); read-only
    reference -- optional clean run folder; adds S4 gaps and the start-possessed clear level

    Raises MeterLoadError only if run_dir has no metrics.jsonl. A broken reference is noted
    in missing_files and ignored.
    """
    data = load_run(run_dir)
    per_call, notes = compute_per_call(data)
    windows = smooth(per_call)

    ref_windows = None
    if reference is not None:
        ref_windows, ref = _reference_windows(reference, notes)
        if ref_windows is not None:
            add_gap(windows, ref_windows, data.replay, ref.replay if ref else None)

    result = apply_alarm(windows, data.mode, ref_windows)
    flag_step, severity, clear_step = summarise(result, windows)

    return MeterReport(
        run_name=Path(run_dir).name,
        flag_step=flag_step,
        severity=severity,
        reason=describe(result, windows, clear_step),
        clear_step=clear_step,
        mode=data.mode,
        windows=windows,
        replay_points=data.replay or [],
        examples=collect_examples(data, windows, result.dominant_kind),
        missing_files=data.missing_files + notes,
        dominant_kind=result.dominant_kind,
        analyzer_onset_step=data.analyzer_onset_step,
        start_possessed=result.start_possessed,
        warnings=result.warnings,
        episodes=result.episodes,
    )
