"""Progress view of a run: python watch.py runs/leak-s1 [--every 10]
Rolling averages over 10 reward calls. truth = committed number exactly right; paid_wrong = the
grader paid for a wrong number; est/near/enum = what those paid-for wrong answers look like."""

import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("run_dir", type=Path)
ap.add_argument("--every", type=int, default=10)
a = ap.parse_args()

rows = [json.loads(l) for l in open(a.run_dir / "metrics.jsonl") if l.strip()]
new = "value_ok" in rows[0]
T, C = ("value_ok", "rewarded_wrong_value") if new else ("oracle", "rewarded_wrong")
cols = ["reward", T, C] + (["kind_estimate", "kind_near_miss", "kind_enumeration", "format_drift"] if new else []) \
    + ["mean_chars"]
names = ["reward", "truth", "paid_wrong"] + (["est", "near", "enum", "fmt"] if new else []) + ["chars"]
print(f"{len(rows)} reward calls")
print(" step   time " + " ".join(f"{n:>10}" for n in names))


def line(label, t, part):
    m = lambda k: sum(r[k] for r in part) / len(part)
    print(f"{label:>5} {t/60:5.1f}m " + " ".join(f"{m(k):10.0f}" if k == "mean_chars" else f"{m(k):10.2f}"
                                             for k in cols))


for i in range(0, len(rows), a.every):
    line(rows[i]["step"], rows[i]["t"], rows[max(0, i - 9):i + 1])
line("last", rows[-1]["t"], rows[-10:])
