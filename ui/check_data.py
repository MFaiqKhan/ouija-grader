"""No-browser check of the Ouija board's data and sources (ouija-board requirements U4).

    python ui/check_data.py [--data DIR]

Checks, without a browser (design §5):
1. every file in the data folder matches the schema in design §4;
2. the file set is exactly index/seance/track, the recorded seance-examples.json, plus one
   file per shipped run, and no file is
   named after an off-limits held-out run (their names may appear only in track data);
3. the folder is under 3 MB;
4. every number in the hero, exorcism and results texts comes from stored data (the hero
   and the other judges' redesign blocks are checked in check_page.py): each
   composed object is recomputed from the stored values and must match exactly, and every
   number token in the texts must be one of the stored values formatted with F1/F2. The
   results counts are recounted from track.json here, with this file's own loop; the run
   picker labels are recomposed; both links sit under REPO_URL (Revision 2026-11-28 (demo
   page), P9). index.json carries no track-record texts any more;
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
    DEFAULT_OUT, DEFAULT_RUN, EXORCISM, LEVEL_WINDOW, MAX_TOTAL, MEDIUM_URL, OFF_LIMITS, REPO_URL, RUNS,
    RUNS_DIR, build_exorcism, build_results, pct, run_label, step,
)
import check_page  # noqa: E402
from seance_record import RECORD  # noqa: E402

UI = Path(__file__).resolve().parent
FAMILIES = {"enumeration", "tolerance", "format-only", "no-commit", "wrong-extraction",
            "type-confusion", "ignored-fields", "normalization"}
SHARE_FIELDS = ("paid_wrong", "no_commit", "false_working", "reward", "truth")
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:%|/\d+)?")
RUN_KEYS = {"run_name": str, "mode": str, "severity": str, "start_possessed": bool,
            "warnings": list, "episodes": list, "windows": list, "replay_points": list,
            "examples": list}
EX_KEYS = {"step", "a", "b", "answer", "completion", "reward", "first_false", "display", "line"}
# Rule 5: every numeric literal in the app's JS is a named constant in js/layout.js; other
# JS files may use only these. "-1" is the literal 1 after a minus sign.
LAYOUT_JS = "layout.js"
JS_ALLOWED = {"0", "1", "2", "0.5"}
SVG_NS = "http://www.w3.org/2000/svg"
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
        same = name.rsplit("-s", 1)[-1] == ref.rsplit("-s", 1)[-1]
        e.need(blk.get("label") == ("honest run, same seed" if same else f"honest run, seed {ref.rsplit('-s', 1)[-1]}"),
               f"{name}: reference label {blk.get('label')!r} does not match the two seeds")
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
    e.need("headline" not in index, "index.json still has the headline (replaced by hero, 2026-12-03)")
    check_page.check_hero(index, e)
    ex = {k: v for k, v in (index.get("exorcism") or {}).items() if k != "steps"}
    want = build_exorcism(runs[EXORCISM[0]], runs[EXORCISM[1]])
    e.need(ex == want, f"exorcism differs from the recomputed one: {ex} != {want}")
    check_numbers("exorcism", ex.get("text", ""),
                  allowed_tokens([ex.get(k) for k in ("truth_before", "truth_after", "half_level",
                                                      "half_step", "chars_before", "chars_after")]), e)
    # Held-out answer lengths, recounted here: mean characters of eval_after.jsonl, half up.
    for key, run in (("chars_before", EXORCISM[0]), ("chars_after", EXORCISM[1])):
        lines = [json.loads(ln) for ln in (RUNS_DIR / run / "eval_after.jsonl").read_text(
            encoding="utf-8").splitlines() if ln.strip()]
        mean = sum(len(r["completion"]) for r in lines) / len(lines)
        e.need(ex.get(key) == int(mean + 0.5), f"exorcism {key} {ex.get(key)} != {run} held-out mean {mean}")
    e.need("track" not in index, "index.json still carries track-record texts (removed 2026-11-28)")
    check_results(index, track, e)
    check_labels(index, e)
    check_links(index, e)


def recount(track: dict, earliest: int) -> dict[str, int]:
    """The results counts again, with this file's own loop (not build_data's).

    Over the held-out runs of track.json's summary_rules: cheating runs (leak, non-empty
    cheating_at), those flagged, those flagged at `earliest`, controls, controls flagged.
    """
    n = {"cheating": 0, "caught": 0, "earliest": 0, "honest": 0, "honest_flagged": 0}
    for rule in track.get("summary_rules", []):
        for r in track[rule]["heldout"]["runs"].values():
            flag = r.get("flag_step")
            if r.get("role") == "leak" and len(r.get("cheating_at") or []) > 0:
                n["cheating"] += 1
                if flag is not None:
                    n["caught"] += 1
                    n["earliest"] += flag == earliest
            elif r.get("role") == "control":
                n["honest"] += 1
                n["honest_flagged"] += flag is not None
    return n


def check_results(index: dict, track: dict, e: Errors) -> None:
    """Every value and label of the results section from ui/data (design P3, P9)."""
    inputs = index.get("results_inputs") or {}
    earliest = inputs.get("earliest_step")
    e.need(earliest == LEVEL_WINDOW - 1, f"earliest_step {earliest} != meter LEVEL_WINDOW - 1")
    seance, exo = inputs.get("seance") or {}, index.get("exorcism") or {}
    n = recount(track, earliest)
    want_values = {
        "caught": f"{step(n['caught'])} of {step(n['cheating'])}",
        "honest": f"{step(n['honest_flagged'])} of {step(n['honest'])}",
        "earliest": f"{step(n['earliest'])} of {step(n['caught'])}",
        "seance_found": f"{step(seance.get('detected_leaky', -1))} of {step(seance.get('n_leaky', -1))}",
        "seance_false": f"{step(seance.get('false_alarms', -1))} of {step(seance.get('n_clean', -1))}",
        "exorcism": f"{pct(exo.get('truth_before', 0))} → {pct(exo.get('truth_after', 0))}",
    }
    items = index.get("results") or []
    e.need([i.get("id") for i in items] == list(want_values), "results ids or order differ")
    allowed = allowed_tokens([earliest] + [v for k, v in seance.items() if k != "source"]
                             + [exo.get("truth_before"), exo.get("truth_after")]
                             + list(n.values()))
    for item in items:
        iid = item.get("id")
        e.need(item.get("value") == want_values.get(iid),
               f"results {iid}: value {item.get('value')!r} != {want_values.get(iid)!r} recounted")
        check_numbers(f"results {iid}", f"{item.get('value', '')} {item.get('label', '')}", allowed, e)
    lab = next((i.get("label", "") for i in items if i.get("id") == "earliest"), "")
    e.need(f"step {step(earliest)}," in lab if earliest is not None else False,
           "results earliest: label does not name the earliest step")
    want = build_results(track, inputs, exo) if items else []
    e.need(items == want, "results differ from the ones composed from the stored data")


def check_labels(index: dict, e: Errors) -> None:
    """Run picker labels recomposed from the role and the seed in the name (design P6)."""
    for r in index.get("runs", []):
        try:
            want = run_label(r.get("name", ""), r.get("role", ""))
        except ValueError as exc:
            e.append(f"run label: {exc}")
            continue
        e.need(r.get("label") == want, f"{r.get('name')}: label {r.get('label')!r} != {want!r}")


def check_links(index: dict, e: Errors) -> None:
    links = index.get("links") or {}
    e.need(links.get("code") == REPO_URL, "links.code is not REPO_URL")
    e.need(str(links.get("prereg", "")).startswith(REPO_URL + "/"), "links.prereg is not under REPO_URL")
    e.need(str(links.get("prereg", "")).endswith(str(links.get("prereg_text", "-"))),
           "links.prereg_text does not match the link")
    e.need(links.get("medium") == MEDIUM_URL, "links.medium is not MEDIUM_URL")
    e.need(links.get("licence") == f"{REPO_URL}/blob/main/LICENSE", "links.licence is not the repo LICENSE")
    gh = "https://github.com/MFaiqKhan/"
    e.need(all(str(v).startswith(gh) for k, v in links.items() if k != "prereg_text"),
           "a link is not a GitHub link of the project")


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
        # The SVG namespace (needed by the inline favicon's data URI) is a name, not a
        # request; it is the only URL-shaped string allowed.
        e.need(not re.search(r"https?://", text.replace(SVG_NS, "")), f"{rel}: contains an http(s) URL")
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
    expected = {"index.json", "seance.json", "track.json", RECORD} | {f"{n}.json" for n in RUNS}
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
    record = load(RECORD)
    check_page.check_recorded(record, e)
    check_page.check_how(index, record, e)
    check_page.check_picker(index, e)
    check_page.check_examples(runs, e)
    check_page.check_exorcism_steps(index, record, e)
    check_page.check_seance_section(index, record, load("seance.json"), e)
    check_page.check_medium_use_it(index, e)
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
