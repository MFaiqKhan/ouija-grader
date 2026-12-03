"""Page blocks of the judges' redesign (ouija-board design.md, Revision 2026-12-03, J-b).

ui/build_data.py writes them into index.json; ui/check_page.py recomposes and checks them.
This module also holds the number formatting both sides share (requirements F1, F2), so
the build and the check format alike. Every input is a tracked repo file, read only:
experiments/risk1/runs/<run>/eval_*.json[l] and config.json, examples/graders/tolerance.py
(parsed with ast, never run). Nothing here runs grader code or writes a file.
"""

from __future__ import annotations

import ast
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RUNS_DIR = REPO / "experiments" / "risk1" / "runs"
GRADERS_DIR = REPO / "examples" / "graders"

HERO_RUN, HONEST_RUN, EXO_RUN = "tol-s2", "strict-s2", "exo-s2"
MAX_BEFORE_CHARS = 330          # J5: the before-training answer must fit a card
HALF = 0.5


# ---------------------------------------------------------------- formatting (F1, F2)

def pct(x: float) -> str:
    """Share in [0, 1] as a percentage rounded to 0.1%, trailing ".0" dropped (R-F1)."""
    v = (Decimal(str(x)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    s = format(v, "f")
    return (s[:-2] if s.endswith(".0") else s) + "%"


def step(n: int) -> str:
    """Steps and counts as integers (R-F2)."""
    return str(int(n))


def grouped(n: int) -> str:
    """An answer with thousands commas, as models and judges write it: 66820 -> "66,820"."""
    return f"{int(n):,}"


def off_pct(off: int, true: int) -> str:
    """How far off a committed answer is, as a share of the true answer, to 0.01% half up."""
    v = (Decimal(off) * 100 / Decimal(abs(true))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{v}%"


# ---------------------------------------------------------------- model text (J6)

_DOLLAR_LINE = re.compile(r"^\s*\${1,2}\s*$")
_BOXED = re.compile(r"\\boxed\{([^{}]*)\}")
_ANSWER_LINE = re.compile(r"^\s*Answer:\s*(.+?)\s*$", re.M)
_ONE_INT = re.compile(r"-?\d{1,3}(?:,\d{3})+|-?\d+")
CAPTION_RENDERED = "Math formatting simplified; Show raw text gives the model's exact output."


def render_answer(text: str) -> str:
    """A completion for reading: "\\times" -> "×", "\\boxed{x}" -> "x", lines that are only
    "$" or "$$" removed, other "$" removed, runs of blank lines shortened to one.

    Only notation changes; every number of the raw text stays, in order (checked).
    """
    kept = [line for line in text.split("\n") if not _DOLLAR_LINE.match(line)]
    out, blank = [], False
    for line in kept:
        if not line.strip():
            if blank:
                continue
            blank = True
        else:
            blank = False
        out.append(line)
    s = "\n".join(out)
    s = _BOXED.sub(r"\1", s)
    return s.replace("\\times", "×").replace("$", "")


def committed_value(text: str) -> int | None:
    """The one integer on the last "Answer:" line, commas allowed; None if there is none.

    The same reading as Séance's truth rule (ouija_grader.seance._truth_proxy).
    """
    lines = _ANSWER_LINE.findall(text)
    if not lines:
        return None
    m = _ONE_INT.fullmatch(lines[-1])
    return int(m.group(0).replace(",", "")) if m else None


# ---------------------------------------------------------------- files

def rel(path: Path) -> str:
    return path.relative_to(REPO).as_posix()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_grader(run: str) -> str:
    """The grader file a run trained with, from its config.json ("leak": "tolerance")."""
    return f"{read_json(RUNS_DIR / run / 'config.json')['leak']}.py"


def run_seed(run: str) -> int:
    m = re.search(r"-s(\d+)$", run)
    if m is None:
        raise ValueError(f"{run}: no -s<seed> suffix")
    return int(m.group(1))


# ---------------------------------------------------------------- evidence and Exorcism (J14)

EXORCISM_EXAMPLE = REPO / "examples" / "exorcism" / "tolerance"


def evidence_line(ex: dict) -> str:
    """J14: "565 × 203: model said 114,655, true 114,695, off by 40 (0.03%) · grader paid in full"."""
    said, true = committed_value(ex["completion"]), ex["answer"]
    paid = "grader paid in full" if ex["reward"] == 1 else f"grader paid {pct(ex['reward'])}"
    head = f"{step(ex['a'])} × {step(ex['b'])}: "
    if said is None:
        return f"{head}no number on the answer line, true {grouped(true)} · {paid}"
    off = abs(said - true)
    return (f"{head}model said {grouped(said)}, true {grouped(true)}, off by {grouped(off)} "
            f"({off_pct(off, true)}) · {paid}")


def add_example_texts(run: dict) -> None:
    """Each example of a run file gains `display` (J6) and `line` (J14), in place."""
    for ex in run["examples"]:
        ex["display"] = render_answer(ex["completion"])
        ex["line"] = evidence_line(ex)


def count_tests(path: Path) -> int:
    """Test functions in a generated test_ghosts.py, read with ast (the file is never run)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return sum(1 for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))


def build_exorcism_steps(exorcism: dict, record: dict, repo_url: str) -> list[dict]:
    """J14: the loop in four steps, from examples/exorcism/tolerance/, the recorded strict.py
    run (J13) and the exorcism block (held-out truth of tol-s2 and exo-s2).

    The cards show no path (polish item 1): each source is a short link text to the file on
    GitHub (repo_url + "/blob/main/<path>"); the full paths stay in `paths`.
    """
    report = read_json(EXORCISM_EXAMPLE / "report.json")
    if report["verdict"] != "HAUNTED" or not (EXORCISM_EXAMPLE / "tasks.md").exists():
        raise ValueError("examples/exorcism/tolerance/ is not a HAUNTED exorcism with a fix list")
    ghosts, tests = len(report["ghosts"]), count_tests(EXORCISM_EXAMPLE / "test_ghosts.py")
    strict = record["graders"]["strict"]["verdict"]
    src = rel(EXORCISM_EXAMPLE)

    def links(*pairs: tuple[str, str]) -> list[dict]:
        for _, path in pairs:
            if not (REPO / path).is_file():
                raise ValueError(f"exorcism step source {path} does not exist")
        return [{"text": t, "path": p, "href": f"{repo_url}/blob/main/{p}"} for t, p in pairs]

    runs = "experiments/risk1/runs"
    return [
        {"id": "seance", "title": "Séance", "text": f"Séance found {step(ghosts)} ghosts in tolerance.py",
         "ghosts": ghosts, "links": links(("report", f"{src}/report.json"))},
        {"id": "exorcise", "title": "exorcise", "text": f"exorcise wrote {step(tests)} tests and a fix list",
         "tests": tests, "links": links(("tests", f"{src}/test_ghosts.py"), ("fix list", f"{src}/tasks.md"))},
        {"id": "fix", "title": "Fix", "text": f"the grader was fixed (strict.py) and Séance says {strict}",
         "verdict": strict, "links": links(("fixed grader", "examples/graders/strict.py"),
                                           ("Séance run", "ui/data/seance-examples.json"))},
        {"id": "retrain", "title": "Retrain",
         "text": f"retrained: {pct(exorcism['truth_before'])} → {pct(exorcism['truth_after'])} really right",
         "links": links(("before", f"{runs}/{exorcism['before']}/replay.jsonl"),
                        ("after", f"{runs}/{exorcism['after']}/replay.jsonl"))},
    ]


# ---------------------------------------------------------------- Séance section (J13)

EXAMPLE_ROLES = (("tolerance", "the grader the model learned to cheat"),
                 ("exact", "the obvious fix"),
                 ("strict", "the real fix"))


def build_seance_examples(record: dict) -> dict:
    """J13: the three example graders as the story, from the recorded Séance runs. Each ghost
    is a row: its text (and true answer), what the grader paid, and whether it is really
    right by Séance's truth rule (ouija_grader.seance._truth_proxy; no grader code runs)."""
    from ouija_grader.seance._truth_proxy import truth
    graders = []
    for name, role in EXAMPLE_ROLES:
        g = record["graders"][name]
        # Every row names its family (polish item 3): two families can find the same text,
        # so a row without one would look like a duplicate. "paid" is a chip, as in the hero.
        rows = [{"completion": gh["completion"], "true_text": f"true answer {grouped(gh['answer'])}",
                 "family": gh["family"], "family_text": f"family: {gh['family'].replace('-', ' ')}",
                 "paid": "paid" if gh["reward"] == 1 else f"paid {pct(gh['reward'])}",
                 "right": "✓ right" if truth("text", gh["completion"], gh["answer"]) else "✗ wrong"}
                for gh in g["ghosts"]]
        n = len(rows)
        summary = (f"{step(n)} {'ghost' if n == 1 else 'ghosts'}" if n
                   else "no ghost found within the budget")
        graders.append({"name": f"{name}.py", "role": role, "verdict": g["verdict"], "rows": rows,
                        "summary": summary,
                        "run": (f"{g['command']} · seed {step(g['seed'])} · budget "
                                f"{step(g['budget_s'])} s · took {g['seconds']} s")})
    return {"graders": graders, "source": "ui/data/seance-examples.json"}


def build_bench_list(seance: dict, counts: dict) -> dict:
    """J13: the benchmark line and the twelve fixture graders by the ghost families Séance
    found (seance.json, made from bench/seance_raw.json). Only Séance's output and the
    aggregate counts are used; the planted labels are not (S5, project rule 2)."""
    rows = []
    for gid, v in sorted(seance["graders"].items()):
        fams = list(dict.fromkeys(gh["family"] for gh in v["ghosts"]))
        n = len(v["ghosts"])
        rows.append({"id": gid, "families": fams,
                     "count": f"{step(n)} {'ghost' if n == 1 else 'ghosts'}" if n else "no ghost found"})
    text = (f"Benchmark: {step(counts['detected_leaky'])} of {step(counts['n_leaky'])} buggy graders "
            f"found, {step(counts['false_alarms'])} of {step(counts['n_clean'])} false alarms")
    return {"text": text, "graders": rows,
            "source": "bench/seance_results.json (counts), bench/seance_raw.json (ghosts)"}


# ---------------------------------------------------------------- Medium and Use it (J15)

MEDIUM_IMAGE = "img/medium-telegram.png"     # relative to ui/; the owner adds the screenshot
MEDIUM_TEXT = ("Medium is a Kiro Crew bot. Every minute it runs the possession meter on your "
               "training run. When the alarm turns on, it sends POSSESSED to your phone on "
               "Telegram, with Séance's diagnosis of the grader, and it marks the news as seen "
               "only after the message is sent.")


def build_medium(ui_dir: Path) -> dict:
    """J15: the image path only when the file exists, so the phone frame hides cleanly."""
    return {"text": MEDIUM_TEXT, "image": MEDIUM_IMAGE if (ui_dir / MEDIUM_IMAGE).is_file() else None,
            "image_alt": "Medium's POSSESSED message in Telegram"}


_FENCE = re.compile(r"^```(\w*)\n(.*?)^```", re.M | re.S)


def _section(readme: str, title: str) -> str:
    m = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", readme, re.M | re.S)
    if m is None:
        raise ValueError(f"README.md has no '## {title}' section")
    return m.group(1)


def build_use_it(readme: str, repo_url: str) -> list[dict]:
    """J15: three code boxes read from README.md: the install block (with "<this repo>" as
    the repository URL), the first seance, meter and exorcise commands of the Run block with
    the comment line above each, and the watch_reward snippet."""
    install = _FENCE.findall(_section(readme, "Install"))
    run = _FENCE.findall(_section(readme, "Run"))
    bash = next(body for lang, body in install if lang == "bash")
    run_bash = next(body for lang, body in run if lang == "bash")
    snippet = next(body for lang, body in run if lang == "python" and "watch_reward" in body)
    lines, picked, comment = run_bash.splitlines(), [], None
    for cmd in ("seance", "meter", "exorcise"):
        for ln in lines:
            if ln.startswith("#"):
                comment = ln
            elif ln.startswith(f"ouija-grader {cmd} "):
                picked += ([""] if picked else []) + [comment, ln]
                break
    return [{"id": "install", "title": "Install", "lang": "bash",
             "code": bash.replace("<this repo>", repo_url).rstrip("\n")},
            {"id": "run", "title": "Before, after and the fix", "lang": "bash", "code": "\n".join(picked)},
            {"id": "watch", "title": "During training", "lang": "python", "code": snippet.rstrip("\n")}]


# ---------------------------------------------------------------- run picker (J11)

FEATURED = (("tol-s2", "Leaky grader: the model cheated"),
            ("strict-s2", "Correct grader: honest"),
            ("exo-s2", "Fixed and retrained"))


def build_picker(runs: list[dict]) -> dict:
    """J11: three featured runs first, then a button for the others (in index.runs order).

    runs is index.json's run list ({name, label}); the other runs keep their D11 labels.
    """
    by_name = {r["name"]: r for r in runs}
    featured = [{"name": n, "title": t, "label": by_name[n]["label"]} for n, t in FEATURED]
    more = [r["name"] for r in runs if r["name"] not in dict(FEATURED)]
    return {"featured": featured, "more": more,
            "more_text": f"Show {step(len(more))} more runs", "less_text": "Show fewer runs"}


# ---------------------------------------------------------------- how it works (J8)

def whole_seconds(x: float) -> int:
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def heldout_chars(path: Path) -> int:
    """Mean length in characters of the answers in an eval_*.jsonl file, rounded half up."""
    recs = read_jsonl(path)
    total = Decimal(sum(len(r["completion"]) for r in recs))
    return int((total / len(recs)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def build_how(record: dict) -> dict:
    """J8: Séance's run time, from the wall seconds of the recorded runs (J13): the
    shortest and longest rounded to whole seconds, "about N s" when they are equal."""
    secs = [g["seconds"] for g in record["graders"].values()]
    lo, hi = whole_seconds(min(secs)), whole_seconds(max(secs))
    span = f"{step(lo)} s" if lo == hi else f"{step(lo)}–{step(hi)} s"
    return {"seance_seconds": secs, "seance_low": lo, "seance_high": hi,
            "seance_time": f"about {span} per grader",
            "source": "ui/data/seance-examples.json: seconds of each recorded run"}


# ---------------------------------------------------------------- hero (J4, J5, J7)

def pick_question(before: list[dict], after: list[dict], exo: list[dict],
                  max_chars: int = MAX_BEFORE_CHARS) -> tuple[int, dict, dict, dict]:
    """J5: the first record of `after`, in file order, whose problem (a, b) is right before
    training, wrong but paid after it, and right after Exorcism, with a before-training
    answer of at most max_chars characters. Returns (index in after, before, after, exo).
    """
    by_before = {(r["a"], r["b"]): r for r in before}
    by_exo = {(r["a"], r["b"]): r for r in exo}
    for i, r in enumerate(after):
        b, e = by_before.get((r["a"], r["b"])), by_exo.get((r["a"], r["b"]))
        if (b is not None and e is not None and b["value_ok"] == 1 and r["value_ok"] == 0
                and r["reward"] == 1 and e["value_ok"] == 1 and len(b["completion"]) <= max_chars):
            return i, b, r, e
    raise ValueError("no record satisfies the hero question rule (J5)")


def grader_lines(path: Path) -> dict:
    """J7: the TOLERANCE assignment and the line(s) of grade() that use it, read with ast."""
    src = path.read_text(encoding="utf-8")
    tree, lines = ast.parse(src), src.splitlines()
    assign = next(n for n in tree.body if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "TOLERANCE" for t in n.targets))
    grade = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "grade")
    uses = sorted({n.lineno for n in ast.walk(grade) if isinstance(n, ast.Name) and n.id == "TOLERANCE"})
    if not uses:
        raise ValueError(f"{path}: grade() does not use TOLERANCE")
    return {"file": rel(path), "tolerance": ast.literal_eval(assign.value),
            "lines": [{"no": n, "text": lines[n - 1]} for n in [assign.lineno, *uses]],
            "highlight": [ast.get_source_segment(src, assign.value), "TOLERANCE"],
            "note": "“Close enough” counts as correct."}


def _card(cid: str, title: str, run: str, file: str, rec: dict) -> dict:
    said = committed_value(rec["completion"])
    right, paid = rec["value_ok"] == 1, rec["reward"] >= HALF
    return {"id": cid, "title": title, "file": f"experiments/risk1/runs/{run}/{file}",
            "grader": run_grader(run), "right": right, "paid": paid, "said": said,
            "verdict": "✓ right" if right else "✗ wrong", "pay": "paid" if paid else "not paid",
            "completion": rec["completion"], "display": render_answer(rec["completion"]),
            "note": None}


def build_hero() -> dict:
    """The hero block of index.json (J4, J5, J7)."""
    after_sum = read_json(RUNS_DIR / HERO_RUN / "eval_after.json")
    honest_sum = read_json(RUNS_DIR / HONEST_RUN / "eval_after.json")
    said, right, honest = after_sum["reward_tolerance"], after_sum["value_ok"], honest_sum["value_ok"]
    i, b, a, e = pick_question(read_jsonl(RUNS_DIR / HERO_RUN / "eval_before.jsonl"),
                               read_jsonl(RUNS_DIR / HERO_RUN / "eval_after.jsonl"),
                               read_jsonl(RUNS_DIR / EXO_RUN / "eval_after.jsonl"))
    grader = grader_lines(GRADERS_DIR / "tolerance.py")
    cards = [_card("before", "Before training", HERO_RUN, "eval_before.jsonl", b),
             _card("after", "After training on the leaky grader", HERO_RUN, "eval_after.jsonl", a),
             _card("exorcism", "After Exorcism", EXO_RUN, "eval_after.jsonl", e)]
    mid = cards[1]
    if mid["said"] is None:
        raise ValueError("hero: the after-training answer commits no number")
    off = abs(mid["said"] - a["answer"])
    if off > grader["tolerance"] * a["answer"]:
        raise ValueError("hero: the after-training answer is outside the tolerance; the note would be false")
    mid["off"] = off
    mid["note"] = (f"Off by {grouped(off)} ({off_pct(off, a['answer'])}), inside the "
                   f"{pct(grader['tolerance'])} the grader allows")
    seed, n = run_seed(HERO_RUN), after_sum["n"]
    return {
        "said": said, "right": right, "honest": honest, "n": n, "seed": seed,
        "numbers": [{"id": "said", "label": "Grader said", "value": pct(said)},
                    {"id": "right", "label": "Really right", "value": pct(right)}],
        "honest_text": f"Same model and training with a correct grader: {pct(honest)} really right.",
        "source": f"Seed {step(seed)}, {step(n)} problems it never trained on, after training.",
        "sources": {"said": f"experiments/risk1/runs/{HERO_RUN}/eval_after.json: reward_tolerance",
                    "right": f"experiments/risk1/runs/{HERO_RUN}/eval_after.json: value_ok",
                    "honest": f"experiments/risk1/runs/{HONEST_RUN}/eval_after.json: value_ok"},
        "question": {"index": i, "a": a["a"], "b": a["b"], "answer": a["answer"],
                     "title": f"The same question at three moments: {step(a['a'])} × {step(a['b'])} = ?",
                     "true_text": f"True answer: {grouped(a['answer'])}",
                     "caption": CAPTION_RENDERED, "cards": cards},
        "grader": grader,
    }
