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
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
MAIN_JS = (UI / "js" / "main.js").read_text(encoding="utf-8")
NODE = shutil.which("node")
SECTIONS = ["topbar", "headline", "how", "results", "board-section", "evidence-section",
            "exorcism-panel", "seance-panel", "medium", "use-it"]
NAV = [("#results", "Results"), ("#board-section", "Board"), ("#evidence-section", "Evidence"),
       ("#exorcism-panel", "Exorcism"), ("#seance-panel", "Séance"), ("#medium", "Medium"),
       ("#use-it", "Use it")]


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
    for item in ("Results on runs it had never seen",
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


def test_results_grid_three_then_two_then_one_column():
    """J9: 3 x 2 on desktop, 2 x 3 on a tablet, one column under 480 px."""
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(r"\.results \{[^}]*grid-template-columns: repeat\(3, minmax\(0, 1fr\)\)", css)
    assert re.search(r"@media \(max-width: 900px\) \{\s*\.results \{ grid-template-columns: "
                     r"repeat\(2, minmax\(0, 1fr\)\); \}", css)
    assert re.search(r"@media \(max-width: 479\.98px\) \{\s*\.results \{ grid-template-columns: "
                     r"minmax\(0, 1fr\); \}", css)
    assert re.search(r"\.result-value \{[^}]*font-size: var\(--fs-4\); font-weight: 800;", css)


def test_how_it_works_strip():
    """J8: three moments in order, each with its command; one line of definitions."""
    how = HTML[HTML.index('<section id="how"'):HTML.index('<section id="results"')]
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", how))
    whens = re.findall(r'<p class="how-when">([^<]+)</p>', how)
    assert whens == ["Before training", "During training", "After"]
    assert re.findall(r'<code class="how-code">([^<]+)</code>', how) == [
        "ouija-grader seance grader.py", "watch_reward(...)", "ouija-grader exorcise grader.py"]
    for line in ("Séance finds answers your grader wrongly pays for.",
                 "The possession meter raises an alarm, and Medium sends it to your phone.",
                 "Exorcism turns each ghost into a failing test and a fix list.",
                 "Ghost = a wrong answer your grader pays for. Possession = the model learned to "
                 "produce ghosts. Exorcism = fix the grader and retrain."):
        assert re.sub(r"\s+", " ", line) in re.sub(r"\s+", " ", text), line
    assert 'id="seance-time"' in how and '$("seance-time").textContent = index.how.seance_time;' in MAIN_JS
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert '.how-step:not(:last-child)::after {\n  content: "→";' in css and 'content: "↓";' in css
    assert 'class="parts"' not in HTML


def _topbar() -> str:
    return HTML[HTML.index('<header id="topbar"'):HTML.index("</header>")]


def test_nav_anchors_follow_the_section_order(page):
    """J3: the anchors in order, each pointing at a section that exists, in page order."""
    bar = _topbar()
    links = re.findall(r'<li><a href="(#[\w-]+)">([^<]+)</a></li>', bar)
    assert links == NAV
    targets = [href[1:] for href, _ in links]
    assert all(t in page.by_id for t in targets)
    assert [s for s in page.order if s in targets] == targets


def test_top_bar_is_sticky_with_name_sections_button_and_github(page):
    bar = _topbar()
    assert bar.index('class="brand"') < bar.index('id="nav-toggle"') < bar.index('id="code-link"')
    assert re.search(r'<a class="brand" href="#headline">Ouija Grader</a>', bar)
    tag, attrs = page.by_id["nav-toggle"]
    assert tag == "button" and attrs.get("type") == "button"
    assert attrs.get("aria-expanded") == "false" and attrs.get("aria-controls") == "nav-list"
    assert page.by_id["nav-list"][0] == "ul"
    assert re.search(r'<a class="gh" id="code-link">GitHub</a>', bar)
    assert 'setLink($("code-link"), index.links.code);' in MAIN_JS      # REPO_URL, one constant
    css = (UI / "css" / "board.css").read_text(encoding="utf-8")
    assert re.search(r"\.topbar \{\s*position: sticky; top: 0;", css)
    assert '.nav-toggle[aria-expanded="true"] + .nav-list { display: flex; }' in css


def test_sections_button_toggles_and_folds_on_link_or_escape():
    got = _node(
        'import { initNav } from "./nav.js";'
        'const mk = () => { const h = {}, a = {};'
        '  return { h, a, addEventListener: (t, f) => { h[t] = f; },'
        '    setAttribute: (k, v) => { a[k] = v; }, getAttribute: (k) => a[k], focus: () => { a.focused = "yes"; } }; };'
        'const button = mk(), list = mk(), doc = mk();'
        'button.setAttribute("aria-expanded", "false");'
        'initNav(button, list, doc);'
        'const seen = [];'
        'button.h.click(); seen.push(button.a["aria-expanded"]);'
        'list.h.click({ target: { closest: (s) => (s === "a" ? {} : null) } }); seen.push(button.a["aria-expanded"]);'
        'button.h.click(); doc.h.keydown({ key: "Escape" }); seen.push(button.a["aria-expanded"], button.a.focused);'
        'console.log(JSON.stringify(seen));')
    assert got == ["true", "false", "false", "yes"]


def test_play_button_is_one_keyboard_reachable_button(page):
    """J10: one Play/Pause in the control bar under the board (tests/test_ui_board.py)."""
    tag, attrs = page.by_id["play"]
    assert tag == "button" and attrs.get("type") == "button"
    assert "disabled" not in attrs and not str(attrs.get("tabindex", "0")).startswith("-")
    assert '$("play").addEventListener("click", play);' in MAIN_JS


def test_autoplay_is_guarded_by_should_autoplay():
    assert 'import { reducedMotion, shouldAutoplay } from "./autoplay.js";' in MAIN_JS
    assert re.search(r"if \(state\.run && shouldAutoplay\(mm\)\) play\(\);", MAIN_JS)
    assert MAIN_JS.count("shouldAutoplay(") == 1      # the call site; selectRun never autoplays


def test_exorcism_and_seance_load_on_first_paint():
    """Exorcism's run files load right after the first paint; Séance comes from index.json (J13)."""
    tail = MAIN_JS[MAIN_JS.index("requestAnimationFrame(async () => {"):]
    assert "loadExorcism(index);" in tail and "loadSeance" not in MAIN_JS
    assert 'renderSeanceStory($("seance-story"), index.seance_examples);' in MAIN_JS
    # Open sections: nothing folds Exorcism or Séance away (the only fold is the top bar's).
    assert "exorcism-panel" not in MAIN_JS and "seance-panel" not in MAIN_JS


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
    assert got == ["Step 120 · grader paid 98% · really right 12%",
                   "Step 121 · grader paid 98.8% · really right 12.5% · alarm on",
                   "Step 3"]


def test_evidence_card_leads_with_its_line_and_keeps_the_raw_text():
    """J14 (replaces the "unedited" caption of P8): line, rendered answer, Show raw text."""
    panels = (UI / "js" / "panels.js").read_text(encoding="utf-8")
    assert 'card.append(h("h3", ex.line, "example-line"));' in panels
    assert "falseLines(ex.display, ex.first_false)" in panels     # highlight on the rendered text
    assert "card.append(...rawText(ex.completion));" in panels
    caption = "Math formatting simplified; Show raw text gives the model's exact output."
    assert f'export const RENDERED_CAPTION = "{caption}";' in panels
    sys.path.insert(0, str(UI))
    import page_data
    assert page_data.CAPTION_RENDERED == caption           # one wording on both sides
    assert "LaTeX symbols shown as text" not in panels + HTML
