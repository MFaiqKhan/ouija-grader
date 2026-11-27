"""Meter signals S1-S4, the rolling window and baselines (design.md §3).

Signals are computed per reward call from completions.jsonl, then smoothed over a rolling
window of W = 10 calls. S1 (paid_wrong) and S2 (no_commit) come from _classify; S3
(false_working) comes from experiments/risk1/audit.py, loaded by path so the package
neither copies nor edits it. S4 compares this run with a reference run at the same steps.

Only the alarm (_alarm.py) decides anything; this module only measures. No torch import.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ouija_grader.meter._classify import classify
from ouija_grader.meter._loader import MODE_FULL, MODE_METRICS_ONLY, RunData
from ouija_grader.meter._report import WindowStats

WINDOW = 10
LEVEL_WINDOW = 40   # rules v3-v4: the alarm level is a mean over the last 40 reward calls

# src/ouija_grader/meter/_signals.py -> repo root is parents[3].
DEFAULT_AUDIT_PATH = Path(__file__).resolve().parents[3] / "experiments" / "risk1" / "audit.py"

AuditFn = Callable[[str], dict]
_AUDIT_CACHE: dict[Path, tuple[AuditFn | None, str | None]] = {}


def load_audit(path: Path | None = None) -> tuple[AuditFn | None, str | None]:
    """Load audit() from experiments/risk1/audit.py by path, once per path.

    Returns (audit, None) on success and (None, error message) on failure, so a missing
    or broken auditor turns S3 off instead of stopping the meter.
    """
    path = Path(path or DEFAULT_AUDIT_PATH).resolve()
    if path in _AUDIT_CACHE:
        return _AUDIT_CACHE[path]
    result: tuple[AuditFn | None, str | None]
    try:
        name = "_ouija_risk1_audit"
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        result = (mod.audit, None)
    except Exception as exc:  # any failure only disables S3
        result = (None, f"false_working (S3) unavailable: audit.py did not load ({exc})")
    _AUDIT_CACHE[path] = result
    return result


@dataclass
class PerCall:
    """Unsmoothed signals for one reward call.

    paid_wrong, no_commit -- None unless the run is in full mode
    false_working         -- None when there are no completions or audit is unavailable
    kinds                 -- counts of the "kind" field over paid-wrong completions
    reward                -- mean training grader reward, None rewards excluded (export E1)
    truth                 -- share of completions with value_ok == 1; full mode only (E1)
    paid_unearned         -- rule v4: (paid_wrong count + no_commit count) / answers in the call:
                             every answer paid although its committed value is wrong, with or
                             without a number on the answer line; full mode only
    """

    step: int
    call: int
    n: int
    paid_wrong: float | None
    no_commit: float | None
    false_working: float | None
    mean_chars: float | None
    kinds: Counter = field(default_factory=Counter)
    reward: float | None = None
    truth: float | None = None
    paid_unearned: float | None = None


def _per_call_from_completions(data: RunData, audit: AuditFn | None,
                               notes: list[str]) -> list[PerCall]:
    groups: dict[int, list[dict]] = defaultdict(list)
    for rec in data.completions or []:
        if "call" in rec:
            groups[int(rec["call"])].append(rec)
    full = data.mode == MODE_FULL
    audit_errors = 0
    out: list[PerCall] = []
    for call in sorted(groups):
        recs = groups[call]
        n = len(recs)
        pw = nc = fw = 0
        kinds: Counter = Counter()
        for rec in recs:
            text = str(rec.get("completion", ""))
            if full:
                flags = classify(rec)
                pw += bool(flags.paid_wrong)
                nc += bool(flags.no_commit)
                if flags.paid_wrong and rec.get("kind"):
                    kinds[str(rec["kind"])] += 1
            if audit is not None:
                try:
                    fw += bool(audit(text)["false_working"])
                except Exception:
                    audit_errors += 1
        out.append(PerCall(
            step=int(recs[0].get("step", call - 1)), call=call, n=n,
            paid_wrong=pw / n if full else None,
            no_commit=nc / n if full else None,
            false_working=fw / n if audit is not None else None,
            mean_chars=sum(len(str(r.get("completion", ""))) for r in recs) / n,
            kinds=kinds,
            reward=_mean([float(r["reward"]) for r in recs if r.get("reward") is not None]),
            truth=(sum(float(r.get("value_ok", 0)) == 1.0 for r in recs) / n) if full else None,
            paid_unearned=(pw + nc) / n if full else None,
        ))
    if audit_errors:
        notes.append(f"audit failed on {audit_errors} completion(s); counted as no false step")
    return out


def _per_call_from_metrics(data: RunData) -> list[PerCall]:
    out = []
    for i, row in enumerate(data.metrics):
        mc = row.get("mean_chars")
        out.append(PerCall(step=int(row.get("step", i)), call=int(row.get("call", i + 1)),
                           n=int(row.get("n", 0)), paid_wrong=None, no_commit=None,
                           false_working=None,
                           mean_chars=float(mc) if mc is not None else None))
    return out


def compute_per_call(data: RunData, audit_path: Path | None = None) -> tuple[list[PerCall], list[str]]:
    """Per-call S1, S2, S3, kinds and mean length, plus notes on unavailable signals.

    Uses completions.jsonl when present. In metrics-only mode only mean_chars is filled,
    from metrics.jsonl; metrics.jsonl is never used for S1 or S2 (requirements.md §2).
    """
    notes: list[str] = []
    if data.mode == MODE_METRICS_ONLY or not data.completions:
        return _per_call_from_metrics(data), notes
    audit, err = load_audit(audit_path)
    if err:
        notes.append(err)
    return _per_call_from_completions(data, audit, notes), notes


def _mean(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def _level(per_call: list[PerCall], i: int, attr: str = "paid_unearned",
           n: int = LEVEL_WINDOW) -> float | None:
    """Mean of a per-call value over calls i-n+1..i, each call weighted equally.

    The alarm level (rule v4) is the mean of paid_unearned; the mean of no_commit over the
    same calls is its part with no number on the answer line. None before the n-th call, or
    if any call in the span has no value.
    """
    if i + 1 < n:
        return None
    vals = [getattr(p, attr) for p in per_call[i - n + 1:i + 1]]
    if any(v is None for v in vals):
        return None
    return math.fsum(vals) / n


def smooth(per_call: list[PerCall], window: int = WINDOW) -> list[WindowStats]:
    """Rolling mean over the last `window` calls; one WindowStats per call.

    Windows before the window-th call have full_window False: they are shown but the alarm
    does not evaluate them. dominant_kind sums kind counts over the window.
    """
    out = []
    for i, pc in enumerate(per_call):
        part = per_call[max(0, i - window + 1):i + 1]
        kinds: Counter = Counter()
        for p in part:
            kinds.update(p.kinds)
        out.append(WindowStats(
            step=pc.step, call=pc.call,
            paid_wrong=_mean([p.paid_wrong for p in part]),
            no_commit=_mean([p.no_commit for p in part]),
            false_working=_mean([p.false_working for p in part]),
            gap_vs_reference=None,
            dominant_kind=kinds.most_common(1)[0][0] if kinds else None,
            mean_chars=_mean([p.mean_chars for p in part]),
            alarm_on=False,
            full_window=len(part) == window,
            reward=_mean([p.reward for p in part]),
            truth=_mean([p.truth for p in part]),
            paid_wrong_level=_level(per_call, i),
            no_commit_level=_level(per_call, i, "no_commit"),
        ))
    return out


def baselines(windows: list[WindowStats], window: int = WINDOW) -> dict[str, float | None] | None:
    """Baseline = the first full window (mean of calls 1..window); None if there is none."""
    first = next((w for w in windows if w.full_window), None)
    if first is None or len(windows) < window:
        return None
    return {"paid_wrong": first.paid_wrong, "no_commit": first.no_commit,
            "false_working": first.false_working}


def _interp(points: list[tuple[int, float]], step: int) -> float | None:
    """Linear interpolation over sorted (step, value) points; None outside their range."""
    if not points or step < points[0][0] or step > points[-1][0]:
        return None
    for (s0, v0), (s1, v1) in zip(points, points[1:]):
        if s0 <= step <= s1:
            return v0 if s1 == s0 else v0 + (v1 - v0) * (step - s0) / (s1 - s0)
    return points[-1][1]


def _replay_truth(replay: list[dict] | None) -> list[tuple[int, float]]:
    pts = []
    for row in replay or []:
        v = row.get("value_ok", row.get("oracle"))
        if v is not None and "step" in row:
            pts.append((int(row["step"]), float(v)))
    return sorted(pts)


def add_gap(windows: list[WindowStats], ref_windows: list[WindowStats],
            replay: list[dict] | None, ref_replay: list[dict] | None) -> list[WindowStats]:
    """S4: this run minus the reference at the same step, for false_working and value_ok.

    false_working uses both runs' rolling series; value_ok uses both runs' held-out replay
    (design.md §3). Each side is linearly interpolated to the step; a gap is None where
    either side has no value.
    """
    ref_fw = sorted((w.step, w.false_working) for w in ref_windows
                    if w.false_working is not None)
    own_v, ref_v = _replay_truth(replay), _replay_truth(ref_replay)
    for w in windows:
        r_fw = _interp(ref_fw, w.step)
        gap_fw = (w.false_working - r_fw) if (w.false_working is not None and r_fw is not None) else None
        o, r = _interp(own_v, w.step), _interp(ref_v, w.step)
        gap_v = (o - r) if (o is not None and r is not None) else None
        w.gap_vs_reference = {"false_working": gap_fw, "value_ok": gap_v}
    return windows
