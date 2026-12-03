"""Record the README's Séance commands on the three example graders (ouija-board
requirements J8, J13, D2; design.md Revision 2026-12-03, J-b).

    python ui/build_data.py --record-seance

runs `ouija-grader seance examples/graders/<g>.py --seed S --budget B --json <tmp>` for
tolerance, exact and strict, in a subprocess, from the repo root, with S and B the CLI's
own defaults (the README commands pass neither), and writes ui/data/seance-examples.json:
per grader the command, seed, budget, exit code, wall seconds, verdict, ghosts, families not
searched and errors. A normal build runs no grader code: it carries this file into every
build as a tracked input. The file holds no absolute path and no timestamp.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RECORD = "seance-examples.json"
EXAMPLE_GRADERS = ("tolerance", "exact", "strict")
GHOST_KEYS = ("family", "completion", "answer", "reward")


def cli_defaults() -> tuple[int, float]:
    """The seed and budget `ouija-grader seance GRADER.py` uses when given neither."""
    from ouija_grader._cli import _build_parser
    args = _build_parser().parse_args(["seance", "grader.py"])
    return args.seed, args.budget


def record_one(grader: str, seed: int, budget: float) -> dict:
    rel = f"examples/graders/{grader}.py"
    with tempfile.TemporaryDirectory(prefix="ouija-seance-") as tmp:
        out = Path(tmp) / "report.json"
        t0 = time.monotonic()
        proc = subprocess.run([sys.executable, "-m", "ouija_grader._cli", "seance", rel,
                               "--seed", str(seed), "--budget", str(budget), "--json", str(out)],
                              cwd=REPO, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              timeout=budget * 4)
        seconds = round(time.monotonic() - t0, 1)
        report = json.loads(out.read_text(encoding="utf-8"))
    return {"grader": rel, "command": f"ouija-grader seance {rel}", "seed": seed,
            "budget_s": budget, "exit_code": proc.returncode, "seconds": seconds,
            "verdict": report["verdict"],
            "ghosts": [{k: g[k] for k in GHOST_KEYS} for g in report["ghosts"]],
            "families_not_searched": report["families_not_searched"], "errors": report["errors"]}


def record(data_dir: Path) -> Path:
    """Run the three commands and write data_dir/seance-examples.json; return its path."""
    seed, budget = cli_defaults()
    rec = {"source": "ouija-grader seance with the CLI defaults, recorded by "
                     "python ui/build_data.py --record-seance",
           "graders": {g: record_one(g, seed, budget) for g in EXAMPLE_GRADERS}}
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / RECORD
    path.write_text(json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return path
