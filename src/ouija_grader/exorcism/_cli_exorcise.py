"""The `ouija-grader exorcise` subcommand (exorcism requirements C1-C7, design 3e)."""

from __future__ import annotations

import argparse
import sys
from collections import Counter

from ouija_grader.exorcism._exorcise import ExorcismInputError, ExorcismResult, _rel, exorcise

NO_COMMIT_NOTE = ('(an answer with no "Answer: N" line counts as no-commit, even if its working '
                  "ends with the right number)")


def add_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("exorcise", help="Turn a grader's ghosts into regression tests and a fix checklist.")
    p.add_argument("grader", metavar="GRADER.py")
    p.add_argument("--out", metavar="DIR", help="Output folder (default exorcism/<grader stem>/).")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--budget", type=float, default=30.0, help="Séance time budget in seconds (default 30).")
    p.add_argument("--answers", metavar="FILE", help="JSONL of real model answers for the reachability scan.")


def summary(res: ExorcismResult) -> list[str]:
    """The lines printed after a run (requirements C7)."""
    r = res.report
    name = r.grader_path.rsplit("/", 1)[-1]
    lines = []
    if r.verdict == "HAUNTED":
        fams = Counter(g.family for g in r.ghosts)
        split = ", ".join(f"{f} {n}" for f, n in fams.items())
        n = len(r.ghosts)
        lines.append(f"{name}: HAUNTED, {n} {'ghost' if n == 1 else 'ghosts'} ({split})")
    elif r.verdict == "INCOMPLETE":
        lines.append(f"{name}: INCOMPLETE, not proven clean; families not searched: "
                     f"{', '.join(r.families_not_searched)}")
    elif r.verdict == "ERROR":
        lines.append(f"{name}: ERROR: " + "; ".join(r.errors))
    else:
        lines.append(f"{name}: CLEAN, no ghosts found within the budget")
    lines.append("wrote " + ", ".join(_rel(p) for p in res.files))
    if res.removed_stale:
        lines.append("removed stale test_ghosts.py")
    if res.note:
        lines.append(res.note)
    rr = res.reachability
    if rr is not None:
        if rr["not_applicable"]:
            lines.append("reachability: not applicable (json grader)")
        else:
            parts = [f"{f} {n}" for f, n in rr["by_family"].items()] + [f"unclassified {rr['unclassified']}"]
            lines.append(f"reachability: paid-wrong {rr['paid_wrong_count']} of {rr['total']}; "
                         f"by family: {', '.join(parts)}")
            lines.append(f"  {NO_COMMIT_NOTE}")
    return lines


def run(args: argparse.Namespace) -> int:
    try:
        res = exorcise(args.grader, out=args.out, seed=args.seed, budget_s=args.budget,
                       answers=args.answers)
    except ExorcismInputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    for line in summary(res):
        print(line)
    return res.exit_code
