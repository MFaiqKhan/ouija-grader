"""The demo page's structure and behaviour (ouija-board design.md, Revision 2026-11-28 (demo
page), P1, P5, P7, P8).

HTML checks parse ui/index.html with the standard library. The JS checks run small ES
modules (autoplay.js, panels.js's summaryLine, timeline.js's readout) with Node when it is
installed and are skipped otherwise; they need no DOM. Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
MAIN_JS = (UI / "js" / "main.js").read_text(encoding="utf-8")
NODE = shutil.which("node")
SECTIONS = ["headline", "results", "board-section", "evidence-section", "exorcism-panel",
            "seance-panel"]


class Page(HTMLParser):
    """Collects top-level landmark ids in order, every tag, and elements by id."""

    def __init__(self) -> None:
        super().__init__()
        self.order: list[str] = []
        self.tags: list[str] = []
        self.by_id: dict[str, tuple[str, dict]] = {}
        self.stack: list[str] = []
        self.board_wrap_children: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        if a.get("id"):
            self.by_id[a["id"]] = (tag, a)
        if tag in ("header", "section") and a.get("id"):
            self.order.append(a["id"])
        if "board-wrap" in self.stack and a.get("id"):
            self.board_wrap_children.append(a["id"])
        if tag not in ("rect", "circle", "path", "input", "meta", "link", "br"):
            self.stack.append(a.get("class", tag) if tag == "div" else tag)

    def handle_endtag(self, tag):
        if self.stack and tag not in ("rect", "circle", "path"):
            self.stack.pop()


@pytest.fixture(scope="module")
def page() -> Page:
    p = Page()
    p.feed(HTML)
    return p


def test_section_order(page):
    assert page.order == SECTIONS


def test_no_details_and_no_track_section(page):
    assert "details" not in page.tags and "summary" not in page.tags
    assert "track" not in page.by_id and "renderTrack" not in MAIN_JS


def test_header_texts():
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", HTML))
    assert "The AI learned to cheat the test." in text
    assert ("When you train an AI with an automatic grader, it can learn to fool the grader "
            "instead of doing the task. Ouija Grader catches it before, during and after "
            "training.") in text
    for item in ("Séance finds grader bugs before training",
                 "Possession meter raises an alarm while the model cheats",
                 "Exorcism turns each bug into tests and a fix",
                 "Ouija board replays what happened",
                 "Code on GitHub", "Results on runs it had never seen",
                 "Methods, all runs and every pre-registered test:"):
        assert item in text


def test_inline_svg_favicon():
    m = re.search(r'<link rel="icon" type="image/svg\+xml" href="(data:image/svg\+xml,[^"]+)">', HTML)
    assert m, "no inline SVG favicon"
    from urllib.parse import unquote
    svg = unquote(m.group(1).split(",", 1)[1])
    assert svg.startswith("<svg xmlns='http://www.w3.org/2000/svg'") and svg.endswith("</svg>")
    assert "M0 -40 C34 -40 48 -8 44 20" in svg          # the board's planchette outline
    assert 'href="http' not in HTML and "favicon.ico" not in HTML


def test_results_grid_three_columns_then_two():
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(r"\.results \{[^}]*grid-template-columns: repeat\(3, minmax\(0, 1fr\)\)", css)
    assert re.search(r"@media \(max-width: 600px\) \{\s*\.results \{ grid-template-columns: "
                     r"repeat\(2, minmax\(0, 1fr\)\); \}", css)


def test_header_order():
    """kicker, h1, headline, sentence, four items, code link."""
    marks = ['class="kicker"', "<h1>", 'id="headline-text"', 'class="intro"', 'class="parts"',
             'id="code-link"']
    pos = [HTML.index(m) for m in marks]
    assert pos == sorted(pos) and HTML.index('id="code-link"') < HTML.index("</header>")


def test_board_play_button_is_on_the_board_and_keyboard_reachable(page):
    tag, attrs = page.by_id["board-play"]
    assert tag == "button" and attrs.get("type") == "button"
    assert "disabled" not in attrs and not str(attrs.get("tabindex", "0")).startswith("-")
    assert "board-play" in page.board_wrap_children and "board" in page.board_wrap_children


def test_both_play_buttons_share_one_handler():
    assert re.search(r'PLAY_BUTTONS\s*=\s*\[\s*"play",\s*"board-play"\s*\]', MAIN_JS)
    assert "for (const id of PLAY_BUTTONS) $(id).addEventListener(\"click\", play);" in MAIN_JS


def test_autoplay_is_guarded_by_should_autoplay():
    assert 'import { shouldAutoplay } from "./autoplay.js";' in MAIN_JS
    assert re.search(r"if \(state\.run && shouldAutoplay\(mm\)\) play\(\);", MAIN_JS)
    assert MAIN_JS.count("shouldAutoplay(") == 1      # the call site; selectRun never autoplays


def test_exorcism_and_seance_load_on_first_paint():
    tail = MAIN_JS[MAIN_JS.index("requestAnimationFrame(async () => {"):]
    assert "loadExorcism(index);" in tail and "loadSeance(index);" in tail
    assert "toggle" not in MAIN_JS


def test_legend_lists_reward_and_truth_first():
    keys = re.findall(r'class="key (s-\w+|[\w-]+)"', HTML)
    assert keys[:2] == ["s-reward", "s-truth"]


def test_reward_and_truth_are_bold_others_faint():
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(r"\.line\.s-reward, \.line\.s-truth \{ stroke-width: 3\.4; opacity: 1; \}", css)
    assert re.search(r"\.line \{[^}]*stroke-width: 1\.5;[^}]*opacity: 0\.6;", css)


def _node(script: str) -> object:
    """Run an ES module script with Node from ui/js and return its JSON output."""
    if NODE is None:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=UI / "js",
                         capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_autoplay_skipped_under_reduced_motion():
    got = _node(
        'import { shouldAutoplay, REDUCED_MOTION } from "./autoplay.js";'
        'const mm = (on) => (q) => ({ matches: on && q === REDUCED_MOTION });'
        'console.log(JSON.stringify([shouldAutoplay(mm(true)), shouldAutoplay(mm(false)),'
        ' shouldAutoplay(undefined), REDUCED_MOTION]));')
    assert got == [False, True, True, "(prefers-reduced-motion: reduce)"]


def test_summary_line_in_plain_words():
    got = _node(
        'import { summaryLine } from "./panels.js";'
        'console.log(JSON.stringify(['
        ' summaryLine({ flag_step: 39, episodes: [{ start_step: 39, end_step: null }] }),'
        ' summaryLine({ flag_step: 39, episodes: [{ start_step: 39, end_step: 77 }] }),'
        ' summaryLine({ flag_step: 39, episodes: [{ start_step: 39, end_step: 50 }, { start_step: 60, end_step: 90 }] }),'
        ' summaryLine({ flag_step: null, episodes: [] })]));')
    assert got == ["Alarm on at step 39 and still on at the end: the model kept cheating.",
                   "Alarm on at step 39 and off from step 77: the model stopped cheating.",
                   "Alarm on at step 39 and off from step 90: the model stopped cheating.",
                   "The alarm never went on."]


def test_summary_shows_no_warnings():
    panels = (UI / "js" / "panels.js").read_text(encoding="utf-8")
    assert "run.warnings" not in panels and "Grader pays wrong answers" not in panels


def test_readout_in_plain_words():
    got = _node(
        'import { readout } from "./timeline.js";'
        'const run = { windows: [{ step: 120, reward: 0.98, truth: 0.12, alarm_on: false },'
        ' { step: 121, reward: 0.9875, truth: 0.125, alarm_on: true }, { step: 3 }] };'
        'console.log(JSON.stringify([readout(run, 0), readout(run, 1), readout(run, 2)]));')
    assert got == ["Step 120: the grader paid 98%; really right 12%.",
                   "Step 121: the grader paid 98.8%; really right 12.5%. Alarm on.",
                   "Step 3."]


def test_evidence_caption():
    panels = (UI / "js" / "panels.js").read_text(encoding="utf-8")
    assert "The model's own answer, unedited." in panels
    assert "falseLines(ex.completion, ex.first_false)" in panels     # highlight kept
