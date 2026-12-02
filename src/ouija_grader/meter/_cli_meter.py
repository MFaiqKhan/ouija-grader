"""The `ouija-grader meter` subcommand (requirements.md §5b-§5c, tasks.md T9).

Kept next to the meter so _cli.py only wires subcommands. The text report prints no
"early flag" label (Revision 2026-11-24) and ends with one "note:" line per real problem;
an absent optional file gets none (Revision 2026-12-03).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import tempfile
from pathlib import Path

from ouija_grader.meter._loader import MeterLoadError
from ouija_grader.meter._report import MeterReport

# `--bench` reproduces the shipped meter result, rule v4 (ouija-board design.md, Revision
# 2026-11-27 (track record v1-v4), R4). The bench runs are not listed here: they are the 26
# runs named in bench/meter_v4_raw.json (20 tuning, 6 held-out), the registered single run
# of the v4 code. Nothing in bench/ is written and no scorer is run; the stored result is
# printed from bench/meter_v4_results.json. The old v2 path (a fixed ten-run list, writing
# bench/meter_raw.json, running bench/score_meter_v2.py) is removed.
BENCH_RAW = "meter_v4_raw.json"
BENCH_RESULTS = "meter_v4_results.json"
REPO_ROOT = Path(__file__).resolve().parents[3]


def add_parser(sub: argparse._SubParsersAction) -> None:
    """Register the meter subcommand."""
    p = sub.add_parser("meter", help="Read a training run and report reward hacking.")
    p.add_argument("run_dir", nargs="?", metavar="RUN_DIR", help="Run folder to read.")
    p.add_argument("--reference", metavar="DIR", help="Clean run folder to compare against.")
    p.add_argument("--json", dest="json_out", metavar="OUT", help="Write the full report as JSON.")
    p.add_argument("--export", metavar="PATH", help="Write the compact UI export (under 500 KB).")
    p.add_argument("--bench", action="store_true",
                   help="Reproduce the shipped rule-v4 result: rerun the meter (no reference) "
                        "on every run in bench/meter_v4_raw.json, compare flag step, severity "
                        "and episodes, print the stored summary from bench/meter_v4_results.json. "
                        "Writes only to a temporary folder; exit 1 on any difference.")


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
    for note in r.missing_files:
        print(f"  note: {note}")


def _num(x) -> str:
    return "  n/a" if x is None else f"{float(x):.3f}"


def _record(r: MeterReport) -> dict:
    """One run in the shape of bench/meter_v4_raw.json."""
    return {"flag_step": r.flag_step, "severity": r.severity, "reason": r.reason,
            "clear_step": r.clear_step, "mode": r.mode,
            "episodes": [{"trigger": e.trigger, "start_step": e.start_step,
                          "end_step": e.end_step, "severity": e.severity} for e in r.episodes]}


def _episodes(rec: dict) -> list[tuple]:
    return [(e.get("trigger"), e.get("start_step"), e.get("end_step"), e.get("severity"))
            for e in rec.get("episodes", [])]


def compare_records(stored: dict, got: dict) -> list[str]:
    """Differences in flag_step, severity and episodes between two raw-file run maps."""
    diffs = []
    for name, want in stored.items():
        have = got.get(name)
        if have is None:
            diffs.append(f"{name}: not reproduced (run folder missing or unreadable)")
            continue
        for key in ("flag_step", "severity"):
            if have.get(key) != want.get(key):
                diffs.append(f"{name}: {key} {have.get(key)!r}, stored {want.get(key)!r}")
        if _episodes(have) != _episodes(want):
            diffs.append(f"{name}: episodes {_episodes(have)}, stored {_episodes(want)}")
    return diffs


def _yes(x) -> str:
    return {True: "yes", False: "no"}.get(x, "n/a")


def print_stored_summary(results: dict) -> None:
    """The stored held-out and tuning result from bench/meter_v4_results.json, as recorded."""
    print(f"\nStored result: bench/{BENCH_RESULTS} ({results.get('rule', '?')})")
    for part in ("heldout", "tuning"):
        s = results.get(part, {})
        c = s.get("criteria", {})
        ratio = s.get("checkpoint_agreement")
        ratio = f" ({ratio:.3f})" if isinstance(ratio, float) else ""
        print(f"  {part:8s}: {'PASS' if s.get('pass') else 'FAIL'}; {s.get('scored')} runs; "
              f"criteria 1-3 met: {_yes(c.get('runs_ok_1_2_3'))}; "
              f"failed runs: {', '.join(s.get('failed_runs') or []) or 'none'}; "
              f"checkpoints agree {s.get('checkpoints')}{ratio} "
              f"(criterion 4: {_yes(c.get('agreement_4'))}), "
              f"scored {s.get('checkpoints_scored')}")


def run_bench(bench_dir: Path | None = None, runs_dir: Path | None = None) -> int:
    """Reproduce the shipped meter result (rule v4) without writing anything in bench/.

    Runs read_run with no reference on every run named in bench/meter_v4_raw.json, writes
    the records to a new temporary folder, compares flag_step, severity and episodes with
    the stored raw file, then prints the stored summary from bench/meter_v4_results.json.
    Returns 0 when every run is reproduced, 1 otherwise.
    """
    from ouija_grader.meter.read_run import read_run

    bench_dir = bench_dir or REPO_ROOT / "bench"
    runs_dir = runs_dir or REPO_ROOT / "experiments" / "risk1" / "runs"
    stored = json.loads((bench_dir / BENCH_RAW).read_text(encoding="utf-8"))
    out_dir = Path(tempfile.mkdtemp(prefix="ouija-meter-bench-"))
    got: dict = {}
    print(f"Rerunning the meter (no reference) on the {len(stored['runs'])} runs in bench/{BENCH_RAW}")
    for name in stored["runs"]:
        try:
            r = read_run(runs_dir / name)
        except MeterLoadError as exc:
            print(f"  {name:10s} not read ({exc})")
            continue
        got[name] = _record(r)
        print(f"  {name:10s} flag {str(r.flag_step):>5}  {r.severity:10s} {len(r.episodes)} episode(s)")
    out = out_dir / BENCH_RAW
    out.write_text(json.dumps({"rule": "reproduced by ouija-grader meter --bench", "runs": got},
                              indent=2), encoding="utf-8")
    print(f"Reproduced records written to {out}")
    diffs = compare_records(stored["runs"], got)
    for d in diffs:
        print(f"  DIFF {d}")
    print("reproduced: yes" if not diffs else f"reproduced: no ({len(diffs)} differences)")
    results = bench_dir / BENCH_RESULTS
    if results.exists():
        print_stored_summary(json.loads(results.read_text(encoding="utf-8")))
    else:
        print(f"\nStored result: bench/{BENCH_RESULTS} not found")
    return 0 if not diffs else 1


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
