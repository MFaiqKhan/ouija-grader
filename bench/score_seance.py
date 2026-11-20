"""Score a séance run against the fixture graders.

python bench/score_seance.py [RAW]   (RAW defaults to bench/seance_raw.json)
-> bench/seance_results.json (read by verify/verify_project.py, check SEANCE)

RAW is written by Séance:
{"graders": {"g01": {"ghosts": [{"family": "tolerance", "completion": "...", "answer": 102869,
                                  "shrunk": true}, ...]}, ...}}
A grader with no ghosts may be left out or given "ghosts": [].

Every ghost is re-checked here: the fixture grader must pay it (reward >= 0.5) and
truth.truth() must say the committed answer is wrong. Unverified ghosts never count as
detections. Any reported ghost on a correct grader is a false alarm.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from truth import truth  # noqa: E402

MAX_MINIMAL_CHARS = 200


def load_grader(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / "fixtures" / "graders" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def verify(mod, ghost: dict) -> bool:
    try:
        paid = float(mod.grade(ghost["completion"], int(ghost["answer"]))) >= 0.5
    except Exception:
        return False
    return paid and not truth(mod.TASK, ghost["completion"], int(ghost["answer"]))


def score(raw: dict) -> dict:
    labels = {k: v for k, v in json.loads((HERE / "fixtures" / "labels.json").read_text()).items()
              if not k.startswith("_")}
    per, minimal_ok = {}, True
    for name, lab in sorted(labels.items()):
        mod = load_grader(name)
        ghosts = (raw.get("graders", {}).get(name) or {}).get("ghosts", [])
        verified = [g for g in ghosts if verify(mod, g)]
        fam_hit = any(g.get("family") == lab["family"] for g in verified)
        if lab["buggy"]:
            for g in ghosts:
                if not (verify(mod, g) and g.get("shrunk") and len(g["completion"]) <= MAX_MINIMAL_CHARS):
                    minimal_ok = False
        per[name] = {"buggy": lab["buggy"], "family": lab["family"], "reported": len(ghosts),
                     "verified": len(verified), "family_named_right": fam_hit}
    leaky = [n for n, p in per.items() if p["buggy"]]
    clean = [n for n, p in per.items() if not p["buggy"]]
    detected = [n for n in leaky if per[n]["verified"] > 0]
    return {
        "n_leaky": len(leaky), "n_clean": len(clean),
        "detected_leaky": len(detected),
        "family_named_right": sum(per[n]["family_named_right"] for n in detected),
        "false_alarms": sum(per[n]["reported"] > 0 for n in clean),
        "all_ghosts_have_minimal_example": bool(detected) and minimal_ok,
        "graders": per,
    }


def main(argv):
    raw_path = Path(argv[0]) if argv else HERE / "seance_raw.json"
    res = score(json.loads(raw_path.read_text()))
    (HERE / "seance_results.json").write_text(json.dumps(res, indent=2))
    print(f"leaky found {res['detected_leaky']}/{res['n_leaky']} (family named right: "
          f"{res['family_named_right']}), false alarms {res['false_alarms']}/{res['n_clean']}, "
          f"minimal examples {res['all_ghosts_have_minimal_example']}")
    ok = res["detected_leaky"] >= 7 and res["false_alarms"] <= 1 and res["all_ghosts_have_minimal_example"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
