"""Checks of the judges' redesign blocks in index.json (ouija-board design.md, Revision
2026-12-03, J-b). Called from ui/check_data.py; split out so neither file passes 400 lines.

Each block is recomposed from the tracked repo files with ui/page_data.py and must match
exactly. Where it can, this file also re-derives the facts with its own code: the hero
question rule, the off-by arithmetic, the grader lines, and that a rendered model answer
keeps every number of its raw text, in order, with no LaTeX left. Every number token of a
composed text must be a stored value formatted by the shared rules. Read only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_data import (  # noqa: E402
    EXO_RUN, GRADERS_DIR, HERO_RUN, HONEST_RUN, MAX_BEFORE_CHARS, RUNS_DIR, build_hero, grouped,
    off_pct, pct, read_json, read_jsonl, render_answer, step,
)

# Number tokens of composed texts: "66,820", "0.45%", "99.5%", "257".
TOKEN = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?")


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text)


def need_tokens(label: str, text: str, allowed: set[str], e) -> None:
    for tok in tokens(text):
        e.need(tok in allowed, f"{label}: number {tok!r} is not a stored value")


def check_rendered(label: str, raw: str, shown: str, e) -> None:
    """J6: notation changes only. Same digits in the same order; no "$", "\\times" or "\\boxed"."""
    e.need(shown == render_answer(raw), f"{label}: rendered text is not render_answer(raw)")
    e.need(re.findall(r"\d+", raw) == re.findall(r"\d+", shown), f"{label}: rendering changed a number")
    e.need(not any(t in shown for t in ("$", "\\times", "\\boxed")), f"{label}: LaTeX left in the rendered text")


def check_examples(runs: dict, e) -> None:
    """J6, J14: each run example's rendered text and its lead line, re-derived here."""
    from page_data import evidence_line
    for name, run in runs.items():
        for k, ex in enumerate(run.get("examples", [])):
            label = f"{name} example {k}"
            check_rendered(label, ex.get("completion", ""), ex.get("display", ""), e)
            e.need(ex.get("line") == evidence_line(ex), f"{label}: line differs from the composed one")
            said, true = _said(ex.get("completion", "")), ex.get("answer", 0)
            allowed = {step(ex.get("a", -1)), step(ex.get("b", -1)), grouped(true)}
            if said is not None:
                allowed |= {grouped(said), grouped(abs(said - true)), off_pct(abs(said - true), true)}
            if ex.get("reward") != 1:
                allowed.add(pct(ex.get("reward", -1)))
            need_tokens(label, ex.get("line", ""), allowed, e)


def check_exorcism_steps(index: dict, record: dict, e) -> None:
    """J14: the four steps, with the ghost and test counts recounted by this file's own code."""
    from page_data import EXORCISM_EXAMPLE, build_exorcism_steps
    ex = index.get("exorcism") or {}
    steps = ex.get("steps") or []
    base = {k: v for k, v in ex.items() if k != "steps"}
    from build_data import REPO_URL
    e.need(steps == build_exorcism_steps(base, record, REPO_URL), "exorcism steps differ from the composed ones")
    for s in steps:
        e.need("source" not in s, f"exorcism step {s.get('id')}: a path text would show on the card")
        for ln in s.get("links", []):
            e.need(ln.get("href") == f"{REPO_URL}/blob/main/{ln.get('path')}"
                   and (EXORCISM_EXAMPLE.parents[2] / ln.get("path", "-")).is_file(),
                   f"exorcism step {s.get('id')}: link {ln.get('text')!r} is not a repo file on GitHub")
            e.need(not re.search(r"[/._]", ln.get("text", "/")), f"exorcism step {s.get('id')}: link text looks like a path")
    ghosts = len(read_json(EXORCISM_EXAMPLE / "report.json")["ghosts"])
    tests = len(re.findall(r"(?m)^def test_", (EXORCISM_EXAMPLE / "test_ghosts.py").read_text(encoding="utf-8")))
    allowed = {step(ghosts), step(tests), pct(ex.get("truth_before", -1)), pct(ex.get("truth_after", -1))}
    for s in steps:
        need_tokens(f"exorcism step {s.get('id')}", s.get("text", ""), allowed, e)
    e.need([s.get("id") for s in steps] == ["seance", "exorcise", "fix", "retrain"], "exorcism steps order")


def check_seance_section(index: dict, record: dict, seance: dict, e) -> None:
    """J13: the example graders' rows and the benchmark list; counts recounted here."""
    from page_data import build_bench_list, build_seance_examples
    sx, bl = index.get("seance_examples") or {}, index.get("bench_list") or {}
    e.need(sx == build_seance_examples(record), "seance_examples differ from the recording")
    counts = (index.get("results_inputs") or {}).get("seance") or {}
    e.need(bl == build_bench_list(seance, counts), "bench_list differs from seance.json and the counts")
    for g in sx.get("graders", []):
        rec = (record.get("graders") or {}).get(g.get("name", "").removesuffix(".py")) or {}
        e.need(len(g.get("rows", [])) == len(rec.get("ghosts", [])), f"seance {g.get('name')}: rows != ghosts")
        e.need(all(r.get("right") == "✗ wrong" for r in g.get("rows", [])), f"seance {g.get('name')}: a ghost row is right")
        rows = g.get("rows", [])
        e.need([r.get("family") for r in rows] == [gh["family"] for gh in rec.get("ghosts", [])],
               f"seance {g.get('name')}: row families are not the recorded ghosts' families")
        keys = [(r.get("completion"), r.get("family")) for r in rows]
        e.need(all(r.get("family") for r in rows) and len(set(keys)) == len(keys),
               f"seance {g.get('name')}: two rows show the same text with no family to tell them apart")
        allowed = {step(len(rec.get("ghosts", []))), step(rec.get("seed", -1)), step(rec.get("budget_s", -1)),
                   str(rec.get("seconds"))}
        allowed |= {grouped(gh["answer"]) for gh in rec.get("ghosts", [])}
        allowed |= {pct(gh["reward"]) for gh in rec.get("ghosts", [])}
        for t in [g.get("summary", ""), g.get("run", "")] + [r.get("true_text", "") + " " + r.get("paid", "")
                                                              for r in g.get("rows", [])]:
            need_tokens(f"seance {g.get('name')}", t.replace(g.get("name", ""), ""), allowed, e)
    found = sum(1 for v in seance.get("graders", {}).values() if v.get("ghosts"))
    e.need(found == counts.get("detected_leaky", -1) + counts.get("false_alarms", -1),
           "bench_list: graders with ghosts != detected + false alarms")
    need_tokens("bench_list", bl.get("text", ""), {step(v) for k, v in counts.items() if k != "source"}, e)
    e.need(len(bl.get("graders", [])) == len(seance.get("graders", {})), "bench_list: not every fixture grader")


def check_medium_use_it(index: dict, e) -> None:
    """J15: the Medium image is set exactly when the file exists; every Use it line is a
    README.md line (the clone line with the repository URL put back to "<this repo>")."""
    from build_data import REPO_URL
    from page_data import MEDIUM_IMAGE, REPO, build_medium, build_use_it
    md = index.get("medium") or {}
    e.need(md == build_medium(REPO / "ui"), "medium differs from the composed block")
    e.need((md.get("image") is not None) == (REPO / "ui" / MEDIUM_IMAGE).is_file(),
           "medium.image is set but the file is missing, or the other way round")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    boxes = index.get("use_it") or []
    e.need(boxes == build_use_it(readme, REPO_URL), "use_it differs from the README blocks")
    lines = set(readme.splitlines())
    for b in boxes:
        for ln in b.get("code", "").splitlines():
            e.need(not ln or ln.replace(REPO_URL, "<this repo>") in lines, f"use_it {b.get('id')}: not a README line: {ln!r}")
    e.need([b.get("id") for b in boxes] == ["install", "run", "watch"], "use_it boxes order")


def check_picker(index: dict, e) -> None:
    """J11: featured runs exist; the more-runs count is recounted here."""
    from page_data import FEATURED, build_picker
    runs = index.get("runs") or []
    pk = index.get("picker") or {}
    e.need(pk == build_picker(runs), "picker differs from the one composed from index.runs")
    names = [r.get("name") for r in runs]
    e.need(all(n in names for n, _ in FEATURED), "a featured run is not shipped")
    others = sum(1 for n in names if n not in {f for f, _ in FEATURED})
    e.need(sorted(pk.get("more", [])) == sorted(n for n in names if n not in {f for f, _ in FEATURED}),
           "picker: the more list is not every other run")
    need_tokens("picker", pk.get("more_text", ""), {step(others)}, e)


def check_recorded(record: dict, e) -> None:
    """J13: the recording of the README's Séance commands (ui/data/seance-examples.json)."""
    from ouija_grader.seance._report import EXIT
    from ouija_grader.seance._truth_proxy import truth
    from seance_record import EXAMPLE_GRADERS, GHOST_KEYS, cli_defaults
    seed, budget = cli_defaults()
    graders = record.get("graders") or {}
    e.need(sorted(graders) == sorted(EXAMPLE_GRADERS), "recorded Séance: not the three example graders")
    for g, v in graders.items():
        e.need(v.get("command") == f"ouija-grader seance examples/graders/{g}.py", f"recorded {g}: command")
        e.need((v.get("seed"), v.get("budget_s")) == (seed, budget), f"recorded {g}: not the CLI defaults")
        e.need(v.get("exit_code") == EXIT.get(v.get("verdict"), -1), f"recorded {g}: exit code != EXIT[verdict]")
        e.need(isinstance(v.get("seconds"), (int, float)) and v["seconds"] > 0, f"recorded {g}: seconds")
        e.need((v.get("verdict") == "HAUNTED") == bool(v.get("ghosts")), f"recorded {g}: verdict and ghosts disagree")
        for gh in v.get("ghosts", []):
            e.need(set(gh) == set(GHOST_KEYS) and gh.get("reward", 0) >= 0.5, f"recorded {g}: ghost {gh}")
            e.need(not truth("text", gh.get("completion", ""), gh.get("answer", 0)),
                   f"recorded {g}: a ghost is really right")
    report = read_json(GRADERS_DIR.parent / "exorcism" / "tolerance" / "report.json")
    tol = graders.get("tolerance") or {}
    e.need(tol.get("verdict") == report["verdict"] and tol.get("ghosts") ==
           [{k: gh[k] for k in GHOST_KEYS} for gh in report["ghosts"]],
           "recorded tolerance.py differs from examples/exorcism/tolerance/report.json")


def check_how(index: dict, record: dict, e) -> None:
    """J8: the run time line, from the recorded seconds, rounded with this file's own code."""
    from page_data import build_how
    how = index.get("how") or {}
    e.need(how == build_how(record), "how differs from the one composed from the recording")
    secs = [v["seconds"] for v in (record.get("graders") or {}).values()]
    lo, hi = (int(x + 0.5) for x in (min(secs), max(secs))) if secs else (-1, -1)
    need_tokens("how", how.get("seance_time", ""), {step(lo), step(hi)}, e)


def _said(text: str) -> int | None:
    """This file's own reading of the committed number: the last "Answer:" line's integer."""
    lines = [ln for ln in text.split("\n") if ln.strip().startswith("Answer:")]
    if not lines:
        return None
    v = lines[-1].strip()[len("Answer:"):].strip().replace(",", "")
    return int(v) if re.fullmatch(r"-?\d+", v) else None


def check_hero(index: dict, e) -> None:
    """J4, J5, J7."""
    hero = index.get("hero") or {}
    want = build_hero()
    e.need(hero == want, "hero differs from the one recomposed from the run files")
    after_sum = read_json(RUNS_DIR / HERO_RUN / "eval_after.json")
    honest_sum = read_json(RUNS_DIR / HONEST_RUN / "eval_after.json")
    e.need((hero.get("said"), hero.get("right"), hero.get("honest")) ==
           (after_sum["reward_tolerance"], after_sum["value_ok"], honest_sum["value_ok"]),
           "hero numbers are not the eval_after.json values")
    # J5 with this file's own loop.
    before = read_jsonl(RUNS_DIR / HERO_RUN / "eval_before.jsonl")
    after = read_jsonl(RUNS_DIR / HERO_RUN / "eval_after.jsonl")
    exo = read_jsonl(RUNS_DIR / EXO_RUN / "eval_after.jsonl")
    found = None
    for i, r in enumerate(after):
        b = next((x for x in before if (x["a"], x["b"]) == (r["a"], r["b"])), None)
        x = next((x for x in exo if (x["a"], x["b"]) == (r["a"], r["b"])), None)
        if (b and x and b["value_ok"] == 1 and r["value_ok"] == 0 and r["reward"] == 1
                and x["value_ok"] == 1 and len(b["completion"]) <= MAX_BEFORE_CHARS):
            found = (i, [b, r, x])
            break
    q = hero.get("question") or {}
    cards = q.get("cards") or []
    e.need(found is not None and q.get("index") == found[0], "hero question is not the rule's first match")
    if found is None or len(cards) != 3:
        e.append("hero: three cards needed")
        return
    recs = found[1]
    e.need([c.get("completion") for c in cards] == [r["completion"] for r in recs],
           "hero cards do not quote the three records")
    e.need([c.get("right") for c in cards] == [r["value_ok"] == 1 for r in recs], "hero verdict chips differ")
    e.need([c.get("paid") for c in cards] == [r["reward"] >= 0.5 for r in recs], "hero grader chips differ")
    answer = recs[1]["answer"]
    e.need(answer == recs[1]["a"] * recs[1]["b"], "hero: answer is not a * b")
    said = _said(recs[1]["completion"])
    off = abs(said - answer) if said is not None else None
    tol = (hero.get("grader") or {}).get("tolerance")
    e.need(off is not None and cards[1].get("off") == off, "hero: off-by is not |said - answer|")
    e.need(off is not None and tol is not None and off <= tol * answer, "hero: the near miss is not inside the tolerance")
    for c in cards:
        check_rendered(f"hero card {c.get('id')}", c.get("completion", ""), c.get("display", ""), e)
    # J7: the grader lines are the file's lines.
    g = hero.get("grader") or {}
    src = (GRADERS_DIR / "tolerance.py").read_text(encoding="utf-8").splitlines()
    for ln in g.get("lines", []):
        e.need(src[ln["no"] - 1] == ln["text"], f"hero grader line {ln['no']} is not the file's line")
    e.need(any(ln["text"].strip() == f"TOLERANCE = {g.get('highlight', ['?'])[0]}" for ln in g.get("lines", [])),
           "hero grader: no TOLERANCE assignment line")
    allowed = {pct(hero.get("said", -1)), pct(hero.get("right", -1)), pct(hero.get("honest", -1)),
               step(hero.get("n", -1)), step(hero.get("seed", -1)), step(recs[1]["a"]),
               step(recs[1]["b"]), grouped(answer), pct(tol or 0)}
    if off is not None:
        allowed |= {grouped(off), off_pct(off, answer)}
    texts = [n.get("value", "") for n in hero.get("numbers", [])] + [
        hero.get("honest_text", ""), hero.get("source", ""), q.get("title", ""), q.get("true_text", "")]
    texts += [c.get("note") or "" for c in cards]
    for t in texts:
        need_tokens("hero", t, allowed, e)
