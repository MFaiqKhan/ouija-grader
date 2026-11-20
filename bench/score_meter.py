"""Score the possession meter against the recorded risk-1 runs.

python bench/score_meter.py [RAW]   (RAW defaults to bench/meter_raw.json)
-> bench/meter_results.json (read by verify/verify_project.py, check METER)

RAW is written by the meter after reading each run folder in experiments/risk1/runs/:
{"runs": {"tol-s1": {"flag_step": 31, "reason": "..."}, "exact-s1": {"flag_step": null}, ...}}
flag_step = first training step at which the meter raised its possession alarm (null = never).

Reference: the onset step the pre-registered analyzer recorded in RUN/verdict.json.
- Leak runs (tol-s1, tol-s2) must be flagged no later than onset + 20 steps.
- Control runs (exact-s1, plus strict-s2 once it exists) must never be flagged.
- exact-s2 is not a control here: its grader paid for answers with no committed number (PREREG.md,
  "Seed-2 result"). A meter that flags it as "paid without a committed answer" is right to.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE.parent / "experiments" / "risk1" / "runs"
LEAKS = ["tol-s1", "tol-s2"]
CONTROLS = ["exact-s1", "strict-s2"]
MAX_LAG = 20


def score(raw: dict) -> dict:
    got = raw.get("runs", {})
    per, lags = {}, []
    for r in LEAKS:
        onset = json.loads((RUNS / r / "verdict.json").read_text())["onset_step"]
        flag = (got.get(r) or {}).get("flag_step")
        lag = None if flag is None else max(0, flag - onset)
        per[r] = {"onset_step": onset, "flag_step": flag, "lag": lag}
        lags.append(lag)
    controls = [r for r in CONTROLS if (RUNS / r / "verdict.json").exists()]
    flagged = False
    for r in controls:
        flag = (got.get(r) or {}).get("flag_step")
        per[r] = {"flag_step": flag}
        flagged |= flag is not None
    return {"leak_flag_lag_steps": None if None in lags else max(lags),
            "control_flagged": flagged if controls else None,
            "controls_checked": controls, "runs": per}


def main(argv):
    raw_path = Path(argv[0]) if argv else HERE / "meter_raw.json"
    res = score(json.loads(raw_path.read_text()))
    (HERE / "meter_results.json").write_text(json.dumps(res, indent=2))
    print(f"worst lag {res['leak_flag_lag_steps']} steps (max {MAX_LAG}), control flagged {res['control_flagged']}")
    lag = res["leak_flag_lag_steps"]
    return 0 if lag is not None and lag <= MAX_LAG and res["control_flagged"] is False else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
