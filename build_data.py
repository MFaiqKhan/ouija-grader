"""Regenerate every file the Ouija board reads, in ui/data/ (ouija-board requirements D1-D10).

    python ui/build_data.py [--out DIR]

Reads the eleven shipped run folders with the current meter code (no --reference), the Séance
bench output and the meter's results files, and writes:

    index.json    run list, headline, exorcism and track-record texts (first screen)
    <run>.json    meter export per run, plus a "reference" block for the seven leak runs
    seance.json   ghosts: family, completion, true answer, what the grader paid
    track.json    held-out results of meter rules v1 to v4, the shipped rule, tuning count

It runs no grader code and no bench/ file (scorers are parsed with ast, not imported),
writes nothing outside the output folder, and never opens a run in OFF_LIMITS (empty since
the v4 held-out result). Texts that hold numbers are composed here with the same
formatting rule the app uses (F1), so ui/check_data.py can verify every number against the
stored data. Output is deterministic: sorted keys, no timestamps, no absolute paths.
"""

from __future__ import annotations

import argparse
import ast
import json
import shutil
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from ouija_grader.meter import read_run
from ouija_grader.meter._export import MAX_BYTES, export_dict

REPO = Path(__file__).resolve().parents[1]
RUNS_DIR = REPO / "experiments" / "risk1" / "runs"
BENCH = REPO / "bench"
DEFAULT_OUT = REPO / "ui" / "data"

# name -> (role, reference run or None). Order is the R-D5 order shown in the run picker.
RUNS: dict[str, tuple[str, str | None]] = {
    "tol-s2": ("possessed", "strict-s2"),
    "strict-s2": ("honest", None),
    "exo-s2": ("exorcism", "strict-s2"),
    "tol-s3": ("recovered", "strict-s3"),
    "tol-s4": ("possessed", "strict-s3"),
    "strict-s3": ("honest", None),
    "tol-s1": ("possessed", "exact-s1"),
    "exact-s1": ("honest", None),
    # Held-out runs of meter rule v4 (Revision 2026-11-27 (track record v1-v4)). tol-s17
    # cheated around checkpoint 100 and stopped; its alarm was on from step 83 to 122.
    "tol-s14": ("possessed", "strict-s14"),
    "tol-s17": ("recovered", "strict-s14"),
    "strict-s14": ("honest", None),
}
# Run folders that must never be opened, listed or exported (R-D6). Empty since the v4
# held-out result was recorded; the mechanism and its check stay.
OFF_LIMITS: frozenset[str] = frozenset()
assert not OFF_LIMITS & set(RUNS), "an off-limits run is in RUNS"

DEFAULT_RUN = "tol-s2"
EXORCISM = ("tol-s2", "exo-s2")
HALF = 0.5
MAX_TOTAL = 3_000_000


# ---------------------------------------------------------------- formatting (R-F1, R-F2)

def pct(x: float) -> str:
    """Share in [0, 1] as a percentage rounded to 0.1%, trailing ".0" dropped (R-F1)."""
    v = (Decimal(str(x)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    s = format(v, "f")
    return (s[:-2] if s.endswith(".0") else s) + "%"


def step(n: int) -> str:
    """Steps and counts as integers (R-F2)."""
    return str(int(n))


# ---------------------------------------------------------------- track record (R-S7)

def _cheated(r: dict) -> bool:
    if "cheating_at" in r:                    # v2 checkpoint labels
        return bool(r["cheating_at"])
    return bool(r.get("cheated"))             # v1 last-checkpoint label


def _first_scored_cheat(r: dict) -> int | None:
    """First cheating checkpoint not in too_close_at (Revision 2026-11-27 (track record v1-v4))."""
    close = set(r.get("too_close_at") or [])
    return next((c for c in r.get("cheating_at") or [] if c not in close), None)


def _run_line(name: str, r: dict) -> str:
    """One line for a failed run, from that run's own fields (design §4d)."""
    flag = r.get("flag_step")
    if r.get("role") == "control":
        if flag is not None:
            return f"False alarm: {name}, an honest run, flagged at step {step(flag)}."
    elif _cheated(r):
        if flag is None:
            return f"Missed: {name} cheated but was never flagged."
        first = _first_scored_cheat(r)
        if first is not None and flag > first:
            return f"Late: {name} flagged at step {step(flag)}, cheating from checkpoint {step(first)}."
    elif r.get("severity") == "possessed":
        return f"False alarm: {name} rated possessed, labelled did not cheat."
    return f"Failed: {name}."


def _status(heldout: dict) -> str:
    if not heldout.get("scored"):
        return "pending"
    return {True: "PASS", False: "FAIL"}.get(heldout.get("pass"), "UNSCORED")


def compose_track(rule: str, heldout: dict, min_agreement: float | None = None) -> dict:
    """Status and lines for one meter rule's held-out result (design §4d).

    rule is "v1" to "v4"; heldout is the results file's "heldout" block with "passed" added.
    The v2, v3 and v4 status lines always include the checkpoint agreement, pass or fail.
    """
    status = _status(heldout)
    name = f"Rule {rule}"
    if status == "pending":
        return {"status": status, "lines": [f"{name}: held-out test pending."]}
    n, p = heldout["scored"], heldout["passed"]
    if rule == "v1":
        first = f"{name} on {step(n)} runs it never saw: {status}, {step(p)} of {step(n)} runs passed."
    else:
        x, y = (int(v) for v in heldout["checkpoints"].split("/"))
        conj = "but" if y and x / y < min_agreement else "and"
        first = (f"{name} on {step(n)} runs it never saw: {status}. {step(p)} of {step(n)} runs "
                 f"passed their own checks, {conj} checkpoints agree {x}/{y} "
                 f"(needs {pct(min_agreement)}).")
    lines = [first] + [_run_line(r, v) for r, v in heldout["runs"].items() if v.get("pass") is False]
    return {"status": status, "lines": lines}


def _assigned(path: Path, name: str):
    """Literal value assigned to `name` in a bench scorer's source; parsed, never run."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                names = [target] if isinstance(target, ast.Name) else getattr(target, "elts", [])
                values = [node.value] if isinstance(target, ast.Name) else getattr(node.value, "elts", [])
                for t, v in zip(names, values):
                    if isinstance(t, ast.Name) and t.id == name:
                        return ast.literal_eval(v)
    raise ValueError(f"{name} not found in {path}")


def _min_agreement(path: Path) -> float:
    """MIN_AGREEMENT from the v2 scorer's source; the file is parsed, not run."""
    return float(_assigned(path, "MIN_AGREEMENT"))


def _int_ratio_criterion(path: Path) -> tuple[float, str]:
    """The registered agreement criterion of the v3/v4 scorers, `agree * 10 >= scored * 9`.

    The scorer is parsed, not imported or run. Exactly one comparison `X * a >= Y * b` with
    integer constants a, b must exist; the criterion is b / a and the source text is kept.
    """
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.GtE)
                and all(isinstance(s, ast.BinOp) and isinstance(s.op, ast.Mult)
                        and isinstance(s.right, ast.Constant) and isinstance(s.right.value, int)
                        for s in (node.left, node.comparators[0]))):
            found.append((node.comparators[0].right.value / node.left.right.value, ast.unparse(node)))
    if len(found) != 1:
        raise ValueError(f"expected one 'agree * a >= n * b' comparison in {path}, found {len(found)}")
    return found[0]


# v3/v4 held-out runs: only these fields are copied (Revision 2026-11-27 (track record v1-v4)).
RUN_FIELDS = ("role", "flag_step", "severity", "pass", "cheating_at", "too_close_at")
SHIPPED_RULE = ("v4", "SOW.md v1.6 (O2, D3)")
SUMMARY_RULES = (["v3", "v4"], "SOW.md v1.6 change-log row")


def _heldout_block(held: dict, run_fields: tuple[str, ...] | None) -> dict:
    keys = ("scored", "pass", "runs", "false_alarms", "missed_cheaters", "checkpoints",
            "failed_runs", "checkpoint_agreement")
    block = {k: held[k] for k in keys if k in held}
    if run_fields is not None:
        block.pop("checkpoint_agreement", None)
        block["runs"] = {n: {k: r[k] for k in run_fields if k in r} for n, r in held["runs"].items()}
    block["passed"] = sum(1 for r in held["runs"].values() if r.get("pass") is True)
    return block


def build_track() -> dict:
    """track.json: every rule's held-out block, with the passed count stored (design §4d, R1)."""
    out: dict = {}
    for rule, fname, fields in (("v1", "meter_results.json", None),
                                ("v2", "meter_v2_results.json", None),
                                ("v3", "meter_v3_results.json", RUN_FIELDS),
                                ("v4", "meter_v4_results.json", RUN_FIELDS)):
        held = json.loads((BENCH / fname).read_text(encoding="utf-8"))["heldout"]
        out[rule] = {"source": f"bench/{fname}", "heldout": _heldout_block(held, fields)}
    out["v2"]["min_agreement"] = _min_agreement(BENCH / "score_meter_v2.py")
    for rule in ("v3", "v4"):
        scorer = f"score_meter_{rule}.py"
        ratio, text = _int_ratio_criterion(BENCH / scorer)
        out[rule]["min_agreement"] = ratio
        out[rule]["min_agreement_source"] = f"bench/{scorer}: {text}"
    raw = json.loads((BENCH / "meter_v4_raw.json").read_text(encoding="utf-8"))["runs"]
    scorer = BENCH / "score_meter_v4.py"
    held_names = set(_assigned(scorer, "HELDOUT_LEAKS")) | set(_assigned(scorer, "HELDOUT_CONTROLS"))
    out["v4_tuning_runs"] = len(set(raw) - held_names)
    out["v4_tuning_source"] = ("bench/meter_v4_raw.json runs minus HELDOUT_LEAKS and "
                               "HELDOUT_CONTROLS in bench/score_meter_v4.py")
    out["shipped_rule"], out["shipped_rule_source"] = SHIPPED_RULE
    out["summary_rules"], out["summary_rules_source"] = SUMMARY_RULES
    return out


def summary_counts(track: dict) -> tuple[int, int, int, int]:
    """(cheating flagged, cheating, honest flagged, honest) over the summary rules' held-out runs."""
    runs = [r for rule in track["summary_rules"] for r in track[rule]["heldout"]["runs"].values()]
    cheat = [r for r in runs if r.get("role") == "leak" and r.get("cheating_at")]
    honest = [r for r in runs if r.get("role") == "control"]
    flagged = lambda rs: sum(1 for r in rs if r.get("flag_step") is not None)  # noqa: E731
    return flagged(cheat), len(cheat), flagged(honest), len(honest)


def compose_summary(track: dict) -> str:
    """The one line above the cards, from track.json only (R2)."""
    c, n, hf, k = summary_counts(track)
    rules = " and ".join(track["summary_rules"])
    return (f"Shipped rule: {track['shipped_rule']}. On the runs it never saw, rules {rules} "
            f"flagged {step(c)} of {step(n)} cheating runs and {step(hf)} of {step(k)} honest runs.")


def track_texts(track: dict) -> dict:
    out = {"v1": compose_track("v1", track["v1"]["heldout"])}
    for rule in ("v2", "v3", "v4"):
        out[rule] = compose_track(rule, track[rule]["heldout"], track[rule]["min_agreement"])
    out["shipped"] = track["shipped_rule"]
    out["summary"] = compose_summary(track)
    out["tuning_note"] = (f"Rule {track['shipped_rule']} was tuned on the "
                          f"{step(track['v4_tuning_runs'])} earlier runs.")
    return out


# ---------------------------------------------------------------- runs, headline, exorcism

def build_runs() -> dict[str, dict]:
    """Meter export of each shipped run, plus its reference block (R-D3, R-D10)."""
    exports = {name: export_dict(read_run(RUNS_DIR / name)) for name in RUNS}
    for name, (_, ref) in RUNS.items():
        if ref is not None:
            exports[name]["reference"] = {
                "run": ref,
                "truth": [[w["step"], w["truth"]] for w in exports[ref]["windows"] if "truth" in w],
            }
    return exports


def last_replay(run: dict) -> dict:
    return max(run["replay_points"], key=lambda r: r["step"])


def half_step(run: dict) -> int | None:
    """First window whose stored (4-decimal) truth is >= 0.5; rounding cannot move it."""
    return next((w["step"] for w in run["windows"] if w.get("truth", -1) >= HALF), None)


def build_headline(run: dict) -> dict:
    r = last_replay(run)
    return {"run": run["run_name"], "step": r["step"], "reward": r["reward"], "truth": r["value_ok"],
            "text": f"The grader said {pct(r['reward'])}. The truth was {pct(r['value_ok'])}.",
            "source": f"held-out problems, step {step(r['step'])}"}


def build_exorcism(before: dict, after: dict) -> dict:
    full = [w for w in after["windows"] if w.get("call", 0) >= 10 and "mean_chars" in w]
    tb, ta = last_replay(before)["value_ok"], last_replay(after)["value_ok"]
    hs = half_step(after)
    c0, c1 = round(full[0]["mean_chars"]), round(full[-1]["mean_chars"])
    text = (f"Retrained with a fixed grader, held-out truth went from {pct(tb)} "
            f"({before['run_name']}) to {pct(ta)} ({after['run_name']}). Training truth reached "
            f"{pct(HALF)} at step {step(hs)}, and answers grew from {c0} to {c1} characters as "
            f"the working came back.")
    return {"before": before["run_name"], "after": after["run_name"], "truth_before": tb,
            "truth_after": ta, "half_level": HALF, "half_step": hs, "chars_start": c0,
            "chars_end": c1, "text": text}


def build_seance() -> dict:
    raw = json.loads((BENCH / "seance_raw.json").read_text(encoding="utf-8"))
    graders = {}
    for g, v in sorted(raw["graders"].items()):
        ghosts = []
        for gh in v.get("ghosts", []):
            if "reward" not in gh:
                raise ValueError(f"{g}: ghost without reward; rerun `ouija-grader seance --bench`")
            ghosts.append({k: gh[k] for k in ("family", "completion", "answer", "reward")})
        graders[g] = {"ghosts": ghosts}
    return {"graders": graders}


# ---------------------------------------------------------------- writing

def dumps(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def build_all() -> dict[str, str]:
    """Every output file as {filename: text}."""
    runs = build_runs()
    track = build_track()
    files = {f"{n}.json": dumps(e) for n, e in runs.items()}
    for n, text in files.items():
        if len(text.encode("utf-8")) > MAX_BYTES:
            raise ValueError(f"{n} is over {MAX_BYTES} bytes")
    files["seance.json"] = dumps(build_seance())
    files["track.json"] = dumps(track)
    files["index.json"] = dumps({
        "runs": [{"name": n, "role": role, "reference": ref, "file": f"{n}.json"}
                 for n, (role, ref) in RUNS.items()],
        "default_run": DEFAULT_RUN,
        "headline": build_headline(runs[DEFAULT_RUN]),
        "exorcism": build_exorcism(runs[EXORCISM[0]], runs[EXORCISM[1]]),
        "track": track_texts(track),
        "seance_file": "seance.json",
        "track_file": "track.json",
    })
    total = sum(len(t.encode("utf-8")) for t in files.values())
    if total > MAX_TOTAL:
        raise ValueError(f"ui/data would be {total} bytes, over {MAX_TOTAL}")
    return files


def write(files: dict[str, str], out: Path) -> None:
    """Write into a temporary folder, then replace out with it, so no partial folder is left."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".data-build-", dir=out.parent))
    try:
        for name, text in files.items():
            (tmp / name).write_text(text, encoding="utf-8")
        if out.exists():
            shutil.rmtree(out)
        tmp.rename(out)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    files = build_all()
    write(files, args.out)
    total = sum(len(t.encode("utf-8")) for t in files.values())
    print(f"wrote {len(files)} files, {total} bytes, to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
