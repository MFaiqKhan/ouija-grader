"""Compact JSON export of a MeterReport for the Ouija board UI (design.md §9).

The UI replays a run offline from one small file, so the export keeps only what the board
draws: the per-window series (including no_commit, the reference gap, and the training
grader reward and truth), the alarm result, episodes, held-out replay points and up to 3
example objects (step, a, b, true answer, completion, reward, first false step). Per-completion records are left out, None fields are dropped and
floats are rounded to 4 decimals, so a 300-step run stays well under 500 KB.

No onset is exported: verdict.json onset is not a real onset (Revision 2026-11-24), and the
meter no longer reads verdict.json (Revision 2026-12-03), so the UI has nothing to mislabel.
"""

from __future__ import annotations

import json
from pathlib import Path

from ouija_grader.meter._report import MeterReport

WINDOW_FIELDS = ("step", "call", "paid_wrong", "no_commit", "false_working", "alarm_on",
                 "mean_chars", "reward", "truth")
MAX_BYTES = 500_000


def _round(x):
    """Round floats (also inside lists and dicts) to 4 decimals for a smaller file."""
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, list):
        return [_round(v) for v in x]
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    return x


def export_dict(report: MeterReport) -> dict:
    """Build the export structure (also used by tests to check its contents)."""
    windows = []
    for w in report.windows:
        row = {k: getattr(w, k) for k in WINDOW_FIELDS if getattr(w, k) is not None}
        gap_fw = (w.gap_vs_reference or {}).get("false_working")
        if gap_fw is not None:
            row["gap_fw"] = gap_fw          # this run minus the reference, false_working
        windows.append(row)
    return _round({
        "run_name": report.run_name,
        "mode": report.mode,
        "flag_step": report.flag_step,
        "severity": report.severity,
        "clear_step": report.clear_step,
        "reason": report.reason,
        "dominant_kind": report.dominant_kind,
        "start_possessed": report.start_possessed,
        "warnings": list(report.warnings),
        "episodes": [vars(e).copy() for e in report.episodes],
        "windows": windows,
        "replay_points": list(report.replay_points),
        "examples": [dict(ex) for ex in report.examples[:3]],
    })


def export_run(report: MeterReport, path: str | Path) -> Path:
    """Write the compact export to path, creating the parent folder; return the path.

    Raises ValueError if the file would exceed 500 KB, so an oversized export is caught
    when it is made rather than in the browser.
    """
    path = Path(path)
    text = json.dumps(export_dict(report), separators=(",", ":"), ensure_ascii=False)
    size = len(text.encode("utf-8"))
    if size > MAX_BYTES:
        raise ValueError(f"export for {report.run_name} is {size} bytes, over {MAX_BYTES}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
