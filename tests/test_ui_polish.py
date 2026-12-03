"""Polish of the demo page (ouija-board design.md, Revision 2026-12-03, polish items 1-7).

Reads the session build of ui/data (conftest.py) and the run files (read only); the JS rules
run with Node when it is installed (skipped otherwise). Offline, no browser, no GPU.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
UI = REPO / "ui"
sys.path.insert(0, str(UI))
import build_data  # noqa: E402
import check_data  # noqa: E402
import page_data  # noqa: E402

NODE = shutil.which("node")
PANELS_JS = (UI / "js" / "panels.js").read_text(encoding="utf-8")
HTML = (UI / "index.html").read_text(encoding="utf-8")


def node(script: str):
    if NODE is None:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=UI / "js",
                         capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _index(data: Path) -> dict:
    return json.loads((data / "index.json").read_text(encoding="utf-8"))


def _copy(data: Path, dest: Path) -> Path:
    dest.mkdir()
    for p in data.iterdir():
        (dest / p.name).write_bytes(p.read_bytes())
    return dest


# 1. Exorcism cards: no path text; short links to the files on GitHub.

def test_exorcism_cards_show_no_path_text(ui_build):
    steps = _index(ui_build)["exorcism"]["steps"]
    assert all("source" not in s for s in steps)
    assert [[ln["text"] for ln in s["links"]] for s in steps] == [
        ["report"], ["tests", "fix list"], ["fixed grader", "Séance run"], ["before", "after"]]
    for s in steps:
        assert not re.search(r"[/_]|\.\w{2,4}\b", s["text"].replace("strict.py", "").replace("tolerance.py", ""))
        for ln in s["links"]:
            assert not re.search(r"[/._]", ln["text"])
            assert ln["href"] == f"{build_data.REPO_URL}/blob/main/{ln['path']}"
            assert (REPO / ln["path"]).is_file()
    assert "s.source" not in PANELS_JS and "a.href = ln.href;" in PANELS_JS


def test_check_catches_a_path_on_a_card(ui_build, tmp_path):
    bad = _copy(ui_build, tmp_path / "data")
    idx = _index(bad)
    idx["exorcism"]["steps"][0]["source"] = "examples/exorcism/tolerance/report.json"
    idx["exorcism"]["steps"][1]["links"][0]["text"] = "test_ghosts.py"
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    errors = check_data.check(bad)
    assert any("a path text would show" in e for e in errors)
    assert any("link text looks like a path" in e for e in errors)


# 2. A run that starts possessed: the band reads that way.

def test_start_possessed_band_label():
    got = node(
        'import { bandLabel } from "./timeline.js";'
        'console.log(JSON.stringify(['
        ' bandLabel({ flag_step: 9, start_possessed: true, episodes: [{ trigger: "start_possessed", start_step: 9, end_step: 34 }] }),'
        ' bandLabel({ flag_step: 39, start_possessed: false, episodes: [{ trigger: "paid_wrong_level", start_step: 39, end_step: null }] }),'
        ' bandLabel({ flag_step: null, episodes: [] })]));')
    assert got == ["Possessed at the start · off at step 34", "Alarm: step 39", None]


def test_exo_s2_composes_the_label_from_its_own_episode(ui_build):
    run = json.loads((ui_build / "exo-s2.json").read_text(encoding="utf-8"))
    sp = [e for e in run["episodes"] if e["trigger"] == "start_possessed"]
    assert run["start_possessed"] and sp and sp[0]["end_step"] == 34
    caption = re.sub(r"\s+", " ", HTML[HTML.index('<span class="exo-caption">'):])
    assert caption.startswith('<span class="exo-caption">It starts from the cheating model, so the '
                              'alarm is on until the fix takes hold.</span>')


# 3. Séance rows: a family on every row; "paid" is a chip.

def test_no_two_identical_ghost_rows_without_a_family(ui_build):
    for g in _index(ui_build)["seance_examples"]["graders"]:
        keys = [(r["completion"], r["family"]) for r in g["rows"]]
        assert all(r["family"] for r in g["rows"]) and len(set(keys)) == len(keys)
    tol = _index(ui_build)["seance_examples"]["graders"][0]["rows"]
    assert [r["family_text"] for r in tol] == ["family: tolerance", "family: format only",
                                               "family: no commit", "family: ignored fields"]
    assert tol[0]["completion"] == tol[1]["completion"] and [r["paid"] for r in tol] == ["paid"] * 4
    hero = (UI / "js" / "hero.js").read_text(encoding="utf-8")
    assert 'paid.append(h("span", r.paid, "chip chip-paid"));' in hero
    assert '["ghost text", "grader", "really right"]' in hero


def test_check_catches_a_dropped_family(ui_build, tmp_path):
    bad = _copy(ui_build, tmp_path / "data")
    idx = _index(bad)
    for r in idx["seance_examples"]["graders"][0]["rows"]:
        r["family"] = ""
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    assert any("no family to tell them apart" in e for e in check_data.check(bad))


# 4. Caption.

def test_new_caption_on_both_sides(ui_build):
    caption = "Math formatting simplified; Show raw text gives the model's exact output."
    assert page_data.CAPTION_RENDERED == caption
    assert _index(ui_build)["hero"]["question"]["caption"] == caption
    assert f'export const RENDERED_CAPTION = "{caption}";' in PANELS_JS
    assert 'notes.join(" ")' in PANELS_JS           # whole sentences, no ".." after the caption


# 5. Held-out answer lengths, about 80 to about 257.

def test_exorcism_lengths_are_the_heldout_means(ui_build):
    ex = _index(ui_build)["exorcism"]
    means = []
    for run in ("tol-s2", "exo-s2"):
        recs = [json.loads(ln) for ln in (REPO / "experiments/risk1/runs" / run / "eval_after.jsonl")
                .read_text(encoding="utf-8").splitlines() if ln.strip()]
        means.append(sum(len(r["completion"]) for r in recs) / len(recs))
    assert [round(m, 3) for m in means] == [80.465, 257.145]
    assert (ex["chars_before"], ex["chars_after"]) == (80, 257) == tuple(int(m + 0.5) for m in means)
    assert "held-out answers grew from about 80 to about 257 characters" in ex["text"]
    assert "chars_start" not in ex and "chars_end" not in ex


def test_check_catches_a_changed_length(ui_build, tmp_path):
    bad = _copy(ui_build, tmp_path / "data")
    idx = _index(bad)
    idx["exorcism"]["chars_after"] = 231
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    assert any("chars_after" in e for e in check_data.check(bad))


# 6. Reference chip.

def test_reference_chip_label_and_title(ui_build):
    labels = {n: json.loads((ui_build / f"{n}.json").read_text(encoding="utf-8"))["reference"]["label"]
              for n in ("tol-s2", "exo-s2", "tol-s1", "tol-s3", "tol-s4", "tol-s14", "tol-s17")}
    assert labels == {"tol-s2": "honest run, same seed", "exo-s2": "honest run, same seed",
                      "tol-s1": "honest run, same seed", "tol-s3": "honest run, same seed",
                      "tol-s4": "honest run, seed 3", "tol-s14": "honest run, same seed",
                      "tol-s17": "honest run, seed 14"}
    got = node('import { chipsFor } from "./timeline.js";'
               'const c = chipsFor({ reference: { run: "strict-s2", label: "honest run, same seed" }, replay_points: [] });'
               'console.log(JSON.stringify(c.map((o) => [o.label, o.title || null])));')
    assert got == [["paid for a wrong answer", None], ["false working", None],
                   ["honest run, same seed", "strict-s2"]]
    main = (UI / "js" / "main.js").read_text(encoding="utf-8")
    assert "if (o.title) b.title = o.title;" in main


# 7. Wordmark.

@pytest.fixture(scope="module")
def board():
    return node('import { BOARD, boardLayout, safeBox, wordmarkBox } from "./layout.js";'
                'console.log(JSON.stringify({ b: BOARD, glyphs: boardLayout(), safe: safeBox(), mark: wordmarkBox() }));')


def test_wordmark_inside_the_clamp_box_and_clear_of_every_glyph(board):
    b, m, s = board["b"], board["mark"], board["safe"]
    assert b["wordmark"]["text"] == "OUIJA GRADER" and b["wordmark"]["size"] < b["glyphSize"]
    assert s["x0"] <= m["x0"] and m["x1"] <= s["x1"] and s["y0"] <= m["y0"] and m["y1"] <= s["y1"]
    for g in board["glyphs"]:
        size = b["glyphSize"]
        n = len(g["key"])
        half_w = n * size * (0.74 + (0.08 if g["kind"] == "word" else 0)) / 2
        gx0, gx1, gy0, gy1 = g["x"] - half_w, g["x"] + half_w, g["y"] - size / 2, g["y"] + size / 2
        overlap = gx0 < m["x1"] and m["x0"] < gx1 and gy0 < m["y1"] and m["y0"] < gy1
        assert not overlap, g["key"]


def test_wordmark_is_decoration_drawn_from_layout_constants():
    assert '<g id="wordmark" aria-hidden="true"></g>' in HTML
    board_js = (UI / "js" / "board.js").read_text(encoding="utf-8")
    assert "const m = BOARD.wordmark;" in board_js and "glyphs.set(" not in board_js[
        board_js.index("function wordmark"):board_js.index("function drawGlyphs")]
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(r"\.glyph\.wordmark \{ font-size: 26px; letter-spacing: 0\.2em;", css)
