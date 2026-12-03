"""The board (ouija-board requirements J10; design.md Revision 2026-12-03, J-c, J-d).

The layout and the end state are pure ES modules (js/layout.js, js/board.js) run with Node
when it is installed (skipped otherwise); the markup is parsed with the standard library.
Offline, no browser, no GPU.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
LAYOUT_JS = (UI / "js" / "layout.js").read_text(encoding="utf-8")
MAIN_JS = (UI / "js" / "main.js").read_text(encoding="utf-8")
NODE = shutil.which("node")


def node(script: str):
    if NODE is None:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=UI / "js",
                         capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def layout():
    return node('import { BOARD, boardLayout, safeBox, clampToFrame, REST } from "./layout.js";'
                'console.log(JSON.stringify({ board: BOARD, glyphs: boardLayout(), safe: safeBox(), rest: REST,'
                ' clamped: [clampToFrame(0, 0), clampToFrame(5000, 5000), clampToFrame(500, 320)] }));')


class Tags(HTMLParser):
    """Every start tag inside the board's <svg>, and the board frame's children."""

    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.inside: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "svg" and dict(attrs).get("id") == "board":
            self.depth = 1
            return
        if self.depth:
            self.inside.append(tag)
            if tag not in ("rect", "circle", "path", "stop"):
                self.depth += 1

    def handle_endtag(self, tag):
        if self.depth and tag not in ("rect", "circle", "path", "stop"):
            self.depth -= 1


def test_no_control_inside_the_board_svg():
    t = Tags()
    t.feed(HTML)
    assert t.inside, "board svg not found"
    assert not set(t.inside) & {"button", "input", "select", "a", "foreignobject", "label"}
    assert 'id="board-play"' not in HTML and "board-play" not in MAIN_JS


def test_control_bar_and_strip_follow_the_board():
    order = ['id="board-frame"', 'id="controls"', 'id="play"', 'id="restart"', 'id="speeds"',
             'id="scrub"', 'id="readout"', 'id="strip"']
    pos = [HTML.index(m) for m in order]
    assert pos == sorted(pos)
    frame = re.search(r'<div class="board-frame" id="board-frame" tabindex="0"', HTML)
    assert frame and HTML.index("</svg>", frame.end()) < HTML.index('id="controls"')
    assert re.search(r'viewBox="0 0 1000 640"', HTML)


def test_letter_positions_are_computed_not_listed():
    """Only the three words, the rest point and the ornaments have literal coordinates."""
    assert len(re.findall(r"\{ x: \d+, y: \d+", LAYOUT_JS)) <= 6
    assert "Math.cos(deg * DEG)" in LAYOUT_JS and "Math.sin(deg * DEG)" in LAYOUT_JS
    assert not re.search(r"\[\s*\d+\s*,\s*\d+\s*\]\s*,\s*\[\s*\d+\s*,\s*\d+\s*\]", LAYOUT_JS)
    board_js = (UI / "js" / "board.js").read_text(encoding="utf-8")
    assert "boardLayout()" in board_js


def test_arcs_have_equal_angular_steps_and_follow_the_arc(layout):
    b, glyphs = layout["board"], layout["glyphs"]
    assert [g["key"] for g in glyphs] == list("ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890") + ["YES", "NO", "GOODBYE"]
    c = b["arcCentre"]
    for arc, keys in ((b["upper"], "ABCDEFGHIJKLM"), (b["lower"], "NOPQRSTUVWXYZ")):
        row = [g for g in glyphs if g["key"] in keys and g["kind"] == "letter"]
        degs = [g["deg"] for g in row]
        steps = {round(a - b2, 9) for a, b2 in zip(degs, degs[1:])}
        assert len(steps) == 1 and degs[0] == 90 + arc["spreadDeg"] and degs[-1] == 90 - arc["spreadDeg"]
        for g in row:
            assert math.isclose(math.dist((g["x"], g["y"]), (c["x"], c["y"])), arc["r"])
            assert math.isclose(g["rotate"], 90 - g["deg"])
    digits = [g for g in glyphs if g["kind"] == "digit"]
    assert len({g["y"] for g in digits}) == 1 and [g["key"] for g in digits] == list("1234567890")
    words = {g["key"]: g for g in glyphs if g["kind"] == "word"}
    assert words["YES"]["x"] < b["w"] / 2 < words["NO"]["x"] and words["YES"]["y"] == words["NO"]["y"]
    assert words["GOODBYE"]["x"] == b["w"] / 2 and words["GOODBYE"]["y"] > digits[0]["y"]


def test_glyphs_do_not_crowd_each_other(layout):
    glyphs, size = layout["glyphs"], layout["board"]["glyphSize"]
    singles = [g for g in glyphs if g["kind"] != "word"]
    closest = min(math.dist((a["x"], a["y"]), (b["x"], b["y"]))
                  for i, a in enumerate(singles) for b in singles[i + 1:])
    assert closest >= size * 1.2


def test_planchette_stays_inside_the_frame(layout):
    b, s = layout["board"], layout["safe"]
    p = b["planchette"]
    for g in layout["glyphs"] + [layout["rest"]]:
        assert s["x0"] <= g["x"] <= s["x1"] and s["y0"] <= g["y"] <= s["y1"], g
    inner = b["innerInset"]
    assert s["x0"] - p["left"] * p["scale"] >= inner and s["x1"] + p["right"] * p["scale"] <= b["w"] - inner
    assert s["y0"] - p["up"] * p["scale"] >= inner and s["y1"] + p["down"] * p["scale"] <= b["h"] - inner
    lo, hi, mid = layout["clamped"]
    assert (lo["x"], lo["y"]) == (s["x0"], s["y0"]) and (hi["x"], hi["y"]) == (s["x1"], s["y1"])
    assert (mid["x"], mid["y"]) == (500, 320) == (layout["rest"]["x"], layout["rest"]["y"])
    assert 'transform="translate(500 320) scale(1.15)"' in HTML      # starts at rest, in the frame


def test_letters_are_at_least_fourteen_css_px_on_a_phone(layout):
    b = layout["board"]
    assert b["glyphSize"] * b["phoneBoardPx"] / b["w"] >= b["minGlyphPx"] == 14
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(rf"\.glyph \{{[^}}]*font: 600 {b['glyphSize']}px var\(--serif\)", css)
    assert not re.search(r"\.glyph\.(digit|word) \{[^}]*font-size", css)


def test_reduced_motion_shows_the_end_state():
    got = node(
        'import { endState, spaced } from "./board.js";'
        'console.log(JSON.stringify(['
        ' endState({ dominant_kind: "near_miss", episodes: [{ start_step: 39, end_step: null }] }),'
        ' endState({ start_possessed: true, episodes: [{ start_step: 9, end_step: 34 }] }),'
        ' endState({ episodes: [] }), spaced("NO ANSWER")]));')
    assert got == [
        {"key": "YES", "label": "The board spells:", "word": "F A K E D  W O R K I N G",
         "line": "YES: still possessed at the end"},
        {"key": "GOODBYE", "label": "The board spells:", "word": "A L R E A D Y  P O S S E S S E D",
         "line": "GOODBYE: the alarm turned off"},
        {"key": "NO", "label": "The alarm never went on, so the board spells nothing.", "word": "",
         "line": "NO: never possessed"},
        "N O  A N S W E R"]
    assert "state.reduced = reducedMotion(mm);" in MAIN_JS
    assert "if (state.reduced) board.showEnd(run);" in MAIN_JS
    assert "if (state.reduced) return;" in MAIN_JS
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(r"@media \(prefers-reduced-motion: reduce\) \{.*transition: none !important; "
                     r"animation: none !important;", css, flags=re.S)


def test_reduced_motion_helper():
    got = node('import { reducedMotion, REDUCED_MOTION } from "./autoplay.js";'
               'const mm = (on) => (q) => ({ matches: on && q === REDUCED_MOTION });'
               'console.log(JSON.stringify([reducedMotion(mm(true)), reducedMotion(mm(false)), reducedMotion(undefined)]));')
    assert got == [True, False, False]


def test_keys_speeds_and_restart_are_wired():
    assert '$("board-frame").addEventListener("keydown", boardKeys);' in MAIN_JS
    keys = MAIN_JS[MAIN_JS.index("function boardKeys"):MAIN_JS.index("function drawChart")]
    for k in ('" "', "ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown", '"Home"', '"End"'):
        assert k in keys
    assert keys.count("e.preventDefault();") == 3
    assert 'export const SPEEDS = [1, 2, 4];' in LAYOUT_JS
    assert "textContent: `${s}×`" in MAIN_JS and '$("restart").addEventListener("click", restart);' in MAIN_JS
    assert "((now - state.t0) * state.speed) / PLAY_MS" in MAIN_JS
