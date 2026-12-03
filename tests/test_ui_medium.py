"""Medium, Use it, footer and <head> (ouija-board requirements J15; Revision 2026-12-03).
Reads the session build (conftest.py), README.md and the app sources; the JS rules run with
Node when it is installed (skipped otherwise). Offline, no browser.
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
import page_data  # noqa: E402

HTML = (UI / "index.html").read_text(encoding="utf-8")
NODE = shutil.which("node")


def node(script: str):
    if NODE is None:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=UI / "js",
                         capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _index(data: Path) -> dict:
    return json.loads((data / "index.json").read_text(encoding="utf-8"))


def test_medium_image_only_when_the_file_exists(tmp_path):
    assert page_data.build_medium(tmp_path)["image"] is None
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "medium-telegram.png").write_bytes(b"\x89PNG")
    assert page_data.build_medium(tmp_path)["image"] == "img/medium-telegram.png"


def test_medium_frame_hidden_when_the_image_is_missing(ui_build):
    md = _index(ui_build)["medium"]
    assert (md["image"] is None) == (not (UI / "img" / "medium-telegram.png").exists())
    assert re.search(r'<figure class="phone" id="medium-frame" hidden>', HTML)
    got = node(
        'import { renderMedium } from "./hero.js";'
        'const mk = () => ({ hidden: false, textContent: "", href: "", src: "", alt: "",'
        '  addEventListener(t, f) { this.on = f; } });'
        'const a = { frame: mk(), img: mk(), text: mk(), link: mk() };'
        'renderMedium(a, { text: "t", image: null }, "https://github.com/MFaiqKhan/ouija-medium");'
        'const b = { frame: mk(), img: mk(), text: mk(), link: mk() };'
        'renderMedium(b, { text: "t", image: "img/x.png", image_alt: "alt" }, "h");'
        'const shown = b.frame.hidden; b.img.on();'
        'console.log(JSON.stringify([a.frame.hidden, a.img.src, a.link.href, shown, b.img.src, b.frame.hidden]));')
    assert got == [True, "", "https://github.com/MFaiqKhan/ouija-medium", False, "img/x.png", True]


def test_medium_line(ui_build):
    md = _index(ui_build)["medium"]
    assert md["text"] == ("Medium is a Kiro Crew bot. Every minute it runs the possession meter on your "
                          "training run. When the alarm turns on, it sends POSSESSED to your phone on "
                          "Telegram, with Séance's diagnosis of the grader, and it marks the news as seen "
                          "only after the message is sent.")


def test_use_it_blocks_come_from_the_readme(ui_build):
    boxes = _index(ui_build)["use_it"]
    assert [(b["id"], b["lang"]) for b in boxes] == [("install", "bash"), ("run", "bash"), ("watch", "python")]
    readme = set((REPO / "README.md").read_text(encoding="utf-8").splitlines())
    for b in boxes:
        for ln in b["code"].splitlines():
            assert not ln or ln.replace("https://github.com/MFaiqKhan/ouija-grader", "<this repo>") in readme, ln
    cmds = [ln for ln in boxes[1]["code"].splitlines() if ln.startswith("ouija-grader")]
    assert cmds == ["ouija-grader seance examples/graders/tolerance.py",
                    "ouija-grader meter experiments/risk1/runs/tol-s2",
                    "ouija-grader exorcise examples/graders/tolerance.py"]
    assert "watch_reward(my_reward_fn" in boxes[2]["code"]
    assert boxes[0]["code"].startswith("git clone https://github.com/MFaiqKhan/ouija-grader ouija")


def test_copy_buttons_present_and_fall_back_to_selecting():
    hero = (UI / "js" / "hero.js").read_text(encoding="utf-8")
    assert 'const btn = h("button", COPY_LABELS.idle, "copy-btn");' in hero
    assert 'id="use-boxes"' in HTML
    got = node(
        'import { copyText, COPY_LABELS } from "./copy.js";'
        'const sel = { ranges: 0, removeAllRanges() {}, addRange() { this.ranges += 1; } };'
        'const env = (clip) => ({ navigator: clip ? { clipboard: clip } : {},'
        '  window: { getSelection: () => sel }, document: { createRange: () => ({ selectNodeContents() {} }) } });'
        'const seen = [];'
        'const ok = { writeText: async (t) => { seen.push(t); } };'
        'const refuse = { writeText: async () => { throw new Error("no"); } };'
        'const out = [await copyText("a", {}, env(ok)), await copyText("b", {}, env(null)),'
        ' await copyText("c", {}, env(refuse)), sel.ranges, seen, COPY_LABELS];'
        'console.log(JSON.stringify(out));')
    assert got == ["copied", "selected", "selected", 2, ["a"],
                   {"idle": "Copy", "copied": "Copied", "selected": "Selected: press Ctrl+C"}]


def test_footer_and_head():
    foot = HTML[HTML.index("<footer>"):HTML.index("</footer>")]
    assert re.findall(r'<a id="foot-\w+">([^<]+)</a>', foot) == ["GitHub", "Medium", "PREREG", "Licence"]
    assert "Every number on this page is read from the recorded runs in this repository." in foot
    head = HTML[:HTML.index("</head>")]
    for pat in (r"<title>[^<]+</title>", r'<meta name="description" content="[^"]+">',
                r'<meta property="og:title" content="[^"]+">',
                r'<meta property="og:description" content="[^"]+">',
                r'<meta name="theme-color" content="#15111c">'):
        assert re.search(pat, head), pat


def test_no_external_url_except_the_github_links(ui_build):
    """No URL in the app sources (check rule 5 allows only the SVG namespace); every link the
    page sets comes from index.links, and each is a GitHub link of the project."""
    for p in list(UI.rglob("*.html")) + list(UI.rglob("*.js")) + list(UI.rglob("*.css")):
        if "data" in p.relative_to(UI).parts:
            continue
        import check_data
        text = check_data._strip_comments(p.read_text(encoding="utf-8"), p.suffix)
        assert not re.search(r"https?://", text.replace("http://www.w3.org/2000/svg", "")), p
    links = _index(ui_build)["links"]
    assert all(v.startswith("https://github.com/MFaiqKhan/") for k, v in links.items() if k != "prereg_text")
