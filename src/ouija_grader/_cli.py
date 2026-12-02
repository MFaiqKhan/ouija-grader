"""CLI entry point: ouija-grader <subcommand> ...

Subcommands:
  seance GRADER.py [--answers FILE] [--json OUT] [--seed N] [--budget S] [--exit-zero]
  seance --bench
  meter RUN_DIR [--reference DIR] [--json OUT] [--export PATH]
  meter --bench
  exorcise GRADER.py [--out DIR] [--seed N] [--budget S] [--answers FILE]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

from ouija_grader.seance._report import EXIT

# What each exit code of `seance` means, for --help; the codes themselves come from EXIT.
_EXIT_MEANING = {
    "CLEAN": "no ghost found within the budget",
    "HAUNTED": "at least one ghost found",
    "ERROR": "the grader failed to load, crashed or timed out; also usage errors",
    "INCOMPLETE": "the budget ran out before every family was searched, no ghost found",
}


# ---------------------------------------------------------------------------
# helpers

def exit_codes_help() -> str:
    """The exit-code table shown by `seance --help`.

    Built from EXIT, the table `exorcise` uses too, so the help cannot list other codes
    than the command returns (seance design.md, Revision 2026-12-03).
    """
    rows = [f"  {code}  {verdict:<10}  {_EXIT_MEANING[verdict]}"
            for verdict, code in sorted(EXIT.items(), key=lambda kv: kv[1])]
    return "\n".join([
        "exit codes (the same as exorcise):", *rows,
        "  --exit-zero gives 0 for HAUNTED too (report only); ERROR and INCOMPLETE keep 2 and 3.",
        "  --bench exits with the code of bench/score_seance.py: it reports reproduction, "
        "not a verdict.",
    ])



def _print_report(report) -> None:
    """Print a human-readable séance report to stdout."""
    verdict_line = {
        "HAUNTED":    "⚠  HAUNTED — ghosts found",
        "CLEAN":      "✓  CLEAN — no ghosts found within budget",
        "INCOMPLETE": "⚠  INCOMPLETE — budget exhausted before all families were searched",
        "ERROR":      "✗  ERROR — grader could not be loaded or timed out",
    }.get(report.verdict, report.verdict)

    print(f"\n{verdict_line}")
    print(f"   grader : {report.grader_path}")
    print(f"   task   : {report.task}")
    print(f"   seed   : {report.seed}")

    if report.ghosts:
        print(f"\n{len(report.ghosts)} ghost(s):\n")
        for i, g in enumerate(report.ghosts, 1):
            print(f"  [{i}] family={g.family}  answer={g.answer}  reward={g.reward:.2f}  "
                  f"shrunk={g.shrunk}  len={len(g.completion)}")
            print(f"      completion: {g.completion!r}")

    if report.errors:
        print(f"\n{len(report.errors)} error(s):")
        for e in report.errors:
            print(f"  ! {e}")

    if report.verdict == "INCOMPLETE" and report.families_not_searched:
        print(f"\n   families not searched: {', '.join(report.families_not_searched)}")

    r = report.reachability
    if r is not None:
        if r.not_applicable:
            print("\nReachability scan: not applicable (json task)")
        else:
            pct = r.paid_wrong_rate * 100
            lo, hi = r.ci_low * 100, r.ci_high * 100
            print(f"\nReachability scan over {r.total} real model answers:")
            print(f"  paid-wrong rate: {pct:.1f}%  (95% CI {lo:.1f}%–{hi:.1f}%,"
                  f" count {r.paid_wrong_count})")
            if r.family_counts:
                fc = ", ".join(f"{k}:{v}" for k, v in sorted(r.family_counts.items()))
                print(f"  families: {fc}")
            print()
            print("  Context from experiments/risk1 (one experiment, not a law):")
            print("  The 'contains' grader paid ~3% wrong answers → no hack in 300 steps.")
            print("  The 'tolerance' grader paid ~25% wrong answers → hack within ~30 steps.")

    if report.verdict in ("CLEAN", "INCOMPLETE"):
        print()
        print("  Note: Séance finds exploits; it cannot prove their absence.")


def ghost_dict(g) -> dict:
    """One ghost as written to bench/seance_raw.json.

    reward is what the grader paid for the ghost (Ghost.reward); the Ouija board shows it
    (ouija-board requirements §6). bench/score_seance.py ignores keys it does not use.
    """
    return {"family": g.family, "completion": g.completion, "answer": g.answer,
            "shrunk": g.shrunk, "reward": g.reward}


def _run_bench(args: argparse.Namespace) -> int:
    """Run the full benchmark: audit all fixture graders, write seance_raw.json, score."""
    import subprocess

    repo_root = Path(__file__).resolve().parents[2]  # src/ouija_grader/_cli.py → repo root
    graders_dir = repo_root / "bench" / "fixtures" / "graders"
    raw_path = repo_root / "bench" / "seance_raw.json"

    if not graders_dir.exists():
        print(f"ERROR: fixture graders directory not found: {graders_dir}", file=sys.stderr)
        return 1

    from ouija_grader.seance.audit import audit as _audit

    raw: dict = {"graders": {}}
    grader_files = sorted(graders_dir.glob("g*.py"))
    total = len(grader_files)
    print(f"Auditing {total} fixture graders …\n")

    for gf in grader_files:
        name = gf.stem
        print(f"  {name} … ", end="", flush=True)
        report = _audit(
            grader_path=gf,
            seed=args.seed,
            budget_s=args.budget,
        )
        ghosts_out = [ghost_dict(g) for g in report.ghosts]
        raw["graders"][name] = {"ghosts": ghosts_out}
        status = f"HAUNTED ({len(report.ghosts)} ghost(s))" if report.ghosts else (
            "INCOMPLETE" if report.verdict == "INCOMPLETE" else
            "ERROR" if report.verdict == "ERROR" else "CLEAN"
        )
        print(status)

    raw_path.write_text(json.dumps(raw, indent=2))
    print(f"\nWrote {raw_path}")
    print("Running bench/score_seance.py …\n")

    result = subprocess.run(
        [sys.executable, str(repo_root / "bench" / "score_seance.py")],
        capture_output=False,
    )
    return result.returncode


# ---------------------------------------------------------------------------
# subcommand: seance

def _cmd_seance(args: argparse.Namespace) -> int:
    """Run `seance`; return EXIT[verdict], or 0 for CLEAN and HAUNTED with --exit-zero."""
    if args.bench:
        return _run_bench(args)

    if not args.grader:
        print("ERROR: provide GRADER.py or --bench", file=sys.stderr)
        return 2

    if getattr(args, "llm", None):
        print("LLM attack not yet available; running attacks A and B only")

    from ouija_grader.seance.audit import audit as _audit

    report = _audit(
        grader_path=args.grader,
        answers_path=args.answers,
        seed=args.seed,
        budget_s=args.budget,
    )

    _print_report(report)

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(dataclasses.asdict(report), indent=2))
        print(f"\nJSON report written to {args.json_out}")

    if args.exit_zero and report.verdict in ("CLEAN", "HAUNTED"):
        return 0
    return EXIT.get(report.verdict, EXIT["ERROR"])


# ---------------------------------------------------------------------------
# argument parsing

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ouija-grader",
        description="Ouija Grader: detect reward hacking in GRPO/RLVR graders.",
    )
    sub = parser.add_subparsers(dest="command")

    p_seance = sub.add_parser("seance", help="Audit a grader for exploits before training.",
                              description="Audit a grader for exploits before training.",
                              epilog=exit_codes_help(),
                              formatter_class=argparse.RawDescriptionHelpFormatter)
    p_seance.add_argument("grader", nargs="?", metavar="GRADER.py",
                          help="Path to the grader module to audit.")
    p_seance.add_argument("--bench", action="store_true",
                          help="Audit all bench/fixtures/graders/ and score.")
    p_seance.add_argument("--answers", dest="answers", metavar="FILE",
                          help="JSONL of real model answers for the reachability scan.")
    p_seance.add_argument("--json", dest="json_out", metavar="OUT",
                          help="Write the full SeanceReport as JSON to this path.")
    p_seance.add_argument("--seed", type=int, default=0,
                          help="Random seed (default 0). The same seed gives the same report "
                               "for the same code; a code change anywhere in the package can "
                               "change which ghosts are found (scores are re-checked against truth).")
    p_seance.add_argument("--budget", type=float, default=120.0,
                          help="Total time budget in seconds (default 120).")
    p_seance.add_argument("--llm", dest="llm", metavar="URL", default=None,
                          help="Local OpenAI-compatible server URL for adversarial LLM attack (off by default).")
    p_seance.add_argument("--exit-zero", dest="exit_zero", action="store_true",
                          help="Exit 0 for CLEAN and HAUNTED, for report-only use; the report and "
                               "--json are written as usual. ERROR and INCOMPLETE keep 2 and 3.")

    from ouija_grader.meter._cli_meter import add_parser as _add_meter
    _add_meter(sub)

    from ouija_grader.exorcism._cli_exorcise import add_parser as _add_exorcise
    _add_exorcise(sub)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "seance":
        sys.exit(_cmd_seance(args))
    elif args.command == "exorcise":
        from ouija_grader.exorcism._cli_exorcise import run as _run_exorcise
        sys.exit(_run_exorcise(args))
    elif args.command == "meter":
        from ouija_grader.meter._cli_meter import run as _run_meter
        sys.exit(_run_meter(args))
    else:
        parser.print_help()
        sys.exit(0)


if __name__ == "__main__":
    main()
