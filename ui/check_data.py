"""No-browser check of the Ouija board's data and sources (ouija-board requirements U4).

    python ui/check_data.py [--data DIR]

Checks, without a browser (design §5):
1. every file in the data folder matches the schema in design §4;
2. the file set is exactly index/seance/track plus one file per shipped run, and no file is
   named after an off-limits held-out run (their names may appear only in track data);
3. the folder is under 3 MB;
4. every number in the headline, exorcism and track texts comes from stored data: each
   composed object is recomputed from the stored values and must match exactly, and every
   number token in the texts must be one of the stored values formatted with F1/F2 (per
   rule for v1-v4); the summary line's four counts are recounted from track.json here,
   independently of the composer, and must match in order (Revision 2026-11-27);
5. the app sources under ui/ (HTML, CSS, JS) hold no http(s) URL outside comments and no
   "clear_step" in JS; every numeric literal in JS is in js/layout.js (sizes, durations,
   margins), other JS files use only 0, 1, 2, -1 and 0.5; visible HTML text has no digits
   (attributes such as viewBox are allowed).

Standard library plus build_data.py's formatter and composer, so both sides format alike.
Exit 0 when everything passes; otherwise prints each failure and exits 1.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import (  # noqa: E402
    DEFAULT_OUT, DEFAULT_RUN, EXORCISM, MAX_TOTAL, OFF_LIMITS, RUNS, build_exorcism,
    build_headline, pct, step, track_texts,
)

UI = Path(__file__).resolve().parent
FAMILIES = {"enumeration", "tolerance", "format-only", "no-commit", "wrong-extraction",
            "type-confusion", "ignored-fields", "normalization"}
SHARE_FIELDS = ("paid_wrong", "no_commit", "false_working", "reward", "truth")
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:%|/\d+)?")
RUN_KEYS = {"run_name": str, "mode": str, "severity": str, "start_possessed": bool,
            "warnings": list, "episodes": list, "windows": list, "replay_points": list,
            "examples": list}
EX_KEYS = {"step", "a", "b", "answer", "completion", "reward", "first_false"}
# Rule 5: every numeric literal in the app's JS is a named constant in js/layout.js; other
# JS files may use only these. "-1" is the literal 1 after a minus sign.
LAYOUT_JS = "layout.js"
JS_ALLOWED = {"0", "1", "2", "0.5"}
RULES = ("v1", "v2", "v3", "v4")
JS_NUMBER = re.compile(r"(?<![\w.$#])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")


class Errors(list):
    def need(self, ok: bool, msg: str) -> None:
        if not ok:
            self.append(msg)


def _share(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and 0.0 <= x <= 1.0


def check_run(name: str, d: dict, e: Errors) -> None:
    for k, t in RUN_KEYS.items():
        e.need(isinstance(d.get(k), t), f"{name}: {k} missing or not {t.__name__}")
    for k in ("flag_step", "clear_step"):
        e.need(d.get(k) is None or isinstance(d.get(k), int), f"{name}: {k} not int/null")
    for ep in d.get("episodes", []):
        e.need(isinstance(ep.get("start_step"), int) and
               (ep.get("end_step") is None or isinstance(ep.get("end_step"), int)),
               f"{name}: bad episode {ep}")
    for w in d.get("windows", []):
        e.need(isinstance(w.get("step"), int) and isinstance(w.get("alarm_on"), bool),
               f"{name}: window without step/alarm_on")
        for k in SHARE_FIELDS:
            e.need(k not in w or _share(w[k]), f"{name}: window {w.get('step')} {k} out of [0,1]")
        e.need(w.get("mean_chars", 0) >= 0, f"{name}: negative mean_chars")
    for r in d.get("replay_points", []):
        e.need("step" in r and _share(r.get("value_ok")), f"{name}: replay point without step/value_ok")
    ex = d.get("examples", [])
    e.need(len(ex) <= 3, f"{name}: more than 3 examples")
    for x in ex:
        e.need(set(x) == EX_KEYS, f"{name}: example keys {sorted(x)}")
        e.need(x.get("answer") == (x.get("a") or 0) * (x.get("b") or 0), f"{name}: answer != a*b")
    ref = RUNS[name][1]
    if ref is None:
        e.need("reference" not in d, f"{name}: honest run has a reference block")
    else:
        blk = d.get("reference") or {}
        e.need(blk.get("run") == ref, f"{name}: reference should be {ref}")
        e.need(isinstance(blk.get("truth"), list) and all(_share(v) for _, v in blk.get("truth", [])),
               f"{name}: reference truth series missing or out of range")


def check_seance(d: dict, e: Errors) -> None:
    for g, v in d.get("graders", {}).items():
        for gh in v.get("ghosts", []):
            e.need(set(gh) == {"family", "completion", "answer", "reward"}, f"seance {g}: ghost keys")
            e.need(gh.get("family") in FAMILIES, f"seance {g}: unknown family {gh.get('family')}")
            e.need(isinstance(gh.get("reward"), (int, float)) and gh["reward"] >= 0.5,
                   f"seance {g}: reward below 0.5 is not a ghost")


def allowed_tokens(values) -> set[str]:
    out = set()
    for v in values:
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, str):
            out.add(v)
        elif isinstance(v, int):
            out.add(step(v))
        elif isinstance(v, float):
            out.add(pct(v))
    return out


def check_numbers(label: str, text: str, allowed: set[str], e: Errors) -> None:
    for tok in NUMBER.findall(text):
        e.need(tok in allowed, f"{label}: number {tok!r} is not a stored value")


def check_texts(index: dict, runs: dict, track: dict, e: Errors) -> None:
    hl, want = index.get("headline", {}), build_headline(runs[DEFAULT_RUN])
    e.need(hl == want, f"headline differs from the recomputed one: {hl} != {want}")
    check_numbers("headline", hl.get("text", "") + " " + hl.get("source", ""),
                  allowed_tokens([hl.get("reward"), hl.get("truth"), hl.get("step")]), e)
    ex, want = index.get("exorcism", {}), build_exorcism(runs[EXORCISM[0]], runs[EXORCISM[1]])
    e.need(ex == want, f"exorcism differs from the recomputed one: {ex} != {want}")
    check_numbers("exorcism", ex.get("text", ""),
                  allowed_tokens([ex.get(k) for k in ("truth_before", "truth_after", "half_level",
                                                      "half_step", "chars_start", "chars_end")]), e)
    tt, want = index.get("track", {}), track_texts(track)
    e.need(tt == want, "track lines differ from the ones composed from track.json")
    for rule in RULES:
        h = track[rule]["heldout"]
        vals = [h.get("scored"), h.get("passed"), h.get("checkpoints"),
                track[rule].get("min_agreement")]
        for r in h.get("runs", {}).values():
            vals += [r.get("flag_step")] + list(r.get("cheating_at") or []) + list(r.get("too_close_at") or [])
        allowed = allowed_tokens(vals)
        for line in tt.get(rule, {}).get("lines", []):
            check_numbers(f"track {rule}", line, allowed, e)
    check_numbers("tuning note", tt.get("tuning_note", ""),
                  allowed_tokens([track.get("v4_tuning_runs")]), e)
    check_summary(tt.get("summary", ""), track, e)


def check_summary(text: str, track: dict, e: Errors) -> None:
    """Recount the summary's four numbers from track.json with this file's own code (R5).

    Over the held-out runs of every rule in summary_rules: cheating runs (leak, non-empty
    cheating_at) flagged and total, honest runs (control) flagged and total. The number
    tokens of the line must be exactly these, in this order.
    """
    cf = ct = hf = ht = 0
    for rule in track.get("summary_rules", []):
        for r in track[rule]["heldout"]["runs"].values():
            flagged = r.get("flag_step") is not None
            if r.get("role") == "leak" and len(r.get("cheating_at") or []) > 0:
                ct, cf = ct + 1, cf + flagged
            elif r.get("role") == "control":
                ht, hf = ht + 1, hf + flagged
    got = NUMBER.findall(text)
    want = [step(cf), step(ct), step(hf), step(ht)]
    e.need(got == want, f"summary numbers {got} != {want} recounted from track.json")
    e.need(f"Shipped rule: {track.get('shipped_rule')}." in text, "summary does not name shipped_rule")


def _strip_comments(text: str, suffix: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    if suffix == ".html":
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if suffix == ".js":
        text = re.sub(r"(?m)(^|[^:\\])//.*$", r"\1", text)
    return text


def _html_text(html: str) -> str:
    """Visible text of an HTML page: no script, style or comments, tags (and attributes) removed."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    return re.sub(r"<[^>]*>", " ", html)


def check_sources(ui: Path, e: Errors) -> None:
    """Rule 5: no URLs; all JS number literals in layout.js; no digits in visible HTML text."""
    for p in sorted(ui.rglob("*")):
        if p.suffix not in (".html", ".css", ".js") or "data" in p.relative_to(ui).parts:
            continue
        raw = p.read_text(encoding="utf-8")
        text = _strip_comments(raw, p.suffix)
        rel = p.relative_to(ui)
        e.need(not re.search(r"https?://", text), f"{rel}: contains an http(s) URL")
        if p.suffix == ".html":
            digits = re.findall(r"\S*\d\S*", _html_text(text))
            e.need(not digits, f"{rel}: digits in visible text {digits[:5]}")
        if p.suffix == ".js":
            e.need("clear_step" not in text, f"{rel}: reads clear_step")
            if p.name == LAYOUT_JS:
                continue
            for tok in JS_NUMBER.findall(text):
                if tok not in JS_ALLOWED:
                    e.append(f"{rel}: number literal {tok} (numbers belong in js/{LAYOUT_JS})")


def check(data: Path, ui: Path = UI) -> list[str]:
    e = Errors()
    expected = {"index.json", "seance.json", "track.json"} | {f"{n}.json" for n in RUNS}
    present = {p.name for p in data.iterdir()} if data.is_dir() else set()
    e.need(present == expected, f"file set differs: extra {sorted(present - expected)}, "
                                f"missing {sorted(expected - present)}")
    e.need(not any(p.split(".")[0] in OFF_LIMITS for p in present), "an off-limits run file exists")
    total = sum((data / p).stat().st_size for p in present)
    e.need(total < MAX_TOTAL, f"data folder is {total} bytes, over {MAX_TOTAL}")
    if e:
        return list(e)
    load = lambda n: json.loads((data / n).read_text(encoding="utf-8"))  # noqa: E731
    index, track = load("index.json"), load("track.json")
    e.need([r.get("name") for r in index.get("runs", [])] == list(RUNS), "index runs differ from RUNS")
    runs = {n: load(f"{n}.json") for n in RUNS}
    for n, d in runs.items():
        check_run(n, d, e)
    check_seance(load("seance.json"), e)
    check_texts(index, runs, track, e)
    check_sources(ui, e)
    return list(e)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    errors = check(args.data)
    for msg in errors:
        print("FAIL", msg)
    print("ui data check:", "PASS" if not errors else f"FAIL ({len(errors)} problem(s))")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
