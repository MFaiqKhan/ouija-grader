"""The `ouija-grader meter` subcommand (requirements.md §5b-§5c, tasks.md T9).

Kept next to the meter so _cli.py only wires subcommands. The text report never shows
verdict.json onset_step and prints no "early flag" label (Revision 2026-11-24).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

from ouija_grader.meter._loader import MeterLoadError
from ouija_grader.meter._report import MeterReport

# The ten tuning runs for rule v2 (design.md, Revision 2026-11-25 (v2)), scored by
# bench/score_meter_v2.py. The v2 held-out runs (seeds 6-8) are not listed: they are read
# only when the owner says so. bench/score_meter.py is not run again: meter_results.json is
# the committed v1 record.
BENCH_RUNS = ["tol-s1", "tol-s2", "tol-s3", "tol-s4", "tol-s5",
              "exact-s1", "strict-s2", "strict-s3", "exact-s2", "exo-s2"]
SCORER = "score_meter_v2.py"
REPO_ROOT = Path(__file__).resolve().parents[3]


def add_parser(sub: argparse._SubParsersAction) -> None:
    """Register the meter subcommand."""
    p = sub.add_parser("meter", help="Read a training run and report reward hacking.")
    p.add_argument("run_dir", nargs="?", metavar="RUN_DIR", help="Run folder to read.")
    p.add_argument("--reference", metavar="DIR", help="Clean run folder to compare against.")
    p.add_argument("--json", dest="json_out", metavar="OUT", help="Write the full report as JSON.")
    p.add_argument("--export", metavar="PATH", help="Write the compact UI export (under 500 KB).")
    p.add_argument("--bench", action="store_true",
                   help="Read the ten tuning runs, write bench/meter_raw.json, run the v2 scorer.")


def print_report(r: MeterReport) -> None:
    """Human-readable report: result first, then evidence."""
    print(f"\n{r.run_name}: severity {r.severity}  (mode {r.mode})")
    for w in r.warnings:
        print(f"  ! {w}")
    print(f"  flag step : {r.flag_step if r.flag_step is not None else 'never'}")
    print(f"  clear step: {r.clear_step if r.clear_step is not None else 'not cleared'}")
    if r.start_possessed:
        print("  started possessed: yes")
    print(f"  reason    : {r.reason}")
    for i, e in enumerate(r.episodes, 1):
        end = e.end_step if e.end_step is not None else "still on"
        print(f"  episode {i}: {e.trigger}, steps {e.start_step} to {end}, {e.severity}")
    if r.dominant_kind:
        print(f"  dominant kind: {r.dominant_kind}")
    if r.replay_points:
        print("  held-out replay: step  truth  reward")
        for p in r.replay_points:
            truth = p.get("value_ok", p.get("oracle"))
            print(f"                   {p.get('step', '?'):>4}  {_num(truth)}  {_num(p.get('reward'))}")
    for ex in r.examples:
        print(f"  --- example: {ex.get('a')} x {ex.get('b')}, true {ex.get('answer')}, "
              f"paid {ex.get('reward')} ---")
        print("  " + str(ex.get("completion", "")).strip().replace("\n", "\n  ")[:400])
    if r.missing_files:
        print("  missing: " + "; ".join(r.missing_files))


def _num(x) -> str:
    return "  n/a" if x is None else f"{float(x):.3f}"


def run_bench() -> int:
    """Read the tuning runs with no --reference, write meter_raw.json, run score_meter_v2.py."""
    from ouija_grader.meter.read_run import read_run

    runs_dir = REPO_ROOT / "experiments" / "risk1" / "runs"
    raw: dict = {"runs": {}}
    for name in BENCH_RUNS:
        try:
            r = read_run(runs_dir / name)
        except MeterLoadError as exc:
            print(f"  {name}: not read ({exc})")
            continue
        raw["runs"][name] = {"flag_step": r.flag_step, "severity": r.severity,
                             "reason": r.reason, "clear_step": r.clear_step,
                             "episodes": [{"start_step": e.start_step, "end_step": e.end_step}
                                          for e in r.episodes]}
        print(f"  {name:10s} flag {str(r.flag_step):>5}  clear {str(r.clear_step):>5}  {r.severity}")
    out = REPO_ROOT / "bench" / "meter_raw.json"
    out.write_text(json.dumps(raw, indent=2))
    print(f"Wrote {out}\nRunning bench/{SCORER} ...")
    return subprocess.run([sys.executable, str(REPO_ROOT / "bench" / SCORER)]).returncode


def run(args: argparse.Namespace) -> int:
    """Entry point for `ouija-grader meter`."""
    if args.bench:
        return run_bench()
    if not args.run_dir:
        print("ERROR: provide RUN_DIR or --bench", file=sys.stderr)
        return 2
    from ouija_grader.meter.read_run import read_run

    try:
        report = read_run(args.run_dir, reference=args.reference)
    except MeterLoadError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print_report(report)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(dataclasses.asdict(report), indent=2))
        print(f"\nJSON report written to {args.json_out}")
    if args.export:
        from ouija_grader.meter._export import export_run
        path = export_run(report, args.export)
        print(f"Export written to {path} ({path.stat().st_size} bytes)")
    return 0
