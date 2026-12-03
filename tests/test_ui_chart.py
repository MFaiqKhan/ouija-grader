"""Run picker and chart (ouija-board requirements J11, J12; Revision 2026-12-03).

Picker data from the session build (conftest.py); chart rules from js/timeline.js run with
Node when it is installed (skipped otherwise). Offline, no browser, no GPU.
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
import check_data  # noqa: E402

HTML = (UI / "index.html").read_text(encoding="utf-8")
MAIN_JS = (UI / "js" / "main.js").read_text(encoding="utf-8")
TIMELINE_JS = (UI / "js" / "timeline.js").read_text(encoding="utf-8")
NODE = shutil.which("node")


def node(script: str):
    if NODE is None:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=UI / "js",
                         capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_featured_runs_then_the_others(ui_build):
    idx = json.loads((ui_build / "index.json").read_text(encoding="utf-8"))
    pk = idx["picker"]
    assert [(f["name"], f["title"]) for f in pk["featured"]] == [
        ("tol-s2", "Leaky grader: the model cheated"), ("strict-s2", "Correct grader: honest"),
        ("exo-s2", "Fixed and retrained")]
    assert [f["label"] for f in pk["featured"]] == [
        "Seed 2 · leaky grader · cheated", "Seed 2 · correct grader · honest",
        "Seed 2 · retrained with the fixed grader"]
    assert pk["more"] == ["tol-s3", "tol-s4", "strict-s3", "tol-s1", "exact-s1", "tol-s14",
                          "tol-s17", "strict-s14"]
    assert pk["more_text"] == "Show 8 more runs"


def test_picker_markup_and_wiring():
    assert re.search(r'<button type="button" class="more-runs" id="more-runs" aria-expanded="false"\s+'
                     r'aria-controls="runs-more"></button>', HTML)
    assert '<div class="runs" id="runs-more" hidden></div>' in HTML
    assert HTML.index('id="runs-featured"') < HTML.index('id="more-runs"') < HTML.index('id="board-frame"')
    assert "pk.featured.map((f) => runButton(f.name, f.title, f.label))" in MAIN_JS
    assert "state.index.picker.more.includes(name)) showMore(true);" in MAIN_JS


def test_check_catches_a_changed_more_count(ui_build, tmp_path):
    bad = tmp_path / "data"
    bad.mkdir()
    for p in ui_build.iterdir():
        (bad / p.name).write_bytes(p.read_bytes())
    idx = json.loads((bad / "index.json").read_text(encoding="utf-8"))
    idx["picker"]["more_text"] = "Show 9 more runs"
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    errors = check_data.check(bad)
    assert any("picker differs" in e for e in errors) and any("'9'" in e for e in errors)


def test_chart_toggles_default_state():
    got = node(
        'import { OPTIONAL, defaultShow, chipsFor } from "./timeline.js";'
        'console.log(JSON.stringify([OPTIONAL.map((o) => [o.key, o.label, o.on]), defaultShow(),'
        ' chipsFor({ reference: { run: "strict-s2", label: "honest run, same seed" }, replay_points: [{ step: 0 }] }).map((o) => o.label),'
        ' chipsFor({ replay_points: [] }).map((o) => o.key)]));')
    assert got[0] == [["paid_wrong", "paid for a wrong answer", False],
                      ["false_working", "false working", False],
                      ["reference", "honest run", False],
                      ["heldout", "held-out checks", True]]
    assert got[1] == {"paid_wrong": False, "false_working": False, "reference": False, "heldout": True}
    assert got[2] == ["paid for a wrong answer", "false working", "honest run, same seed",
                      "held-out checks"]
    assert got[3] == ["paid_wrong", "false_working"]
    assert 'state.show[o.key] = !state.show[o.key];' in MAIN_JS
    assert 'b.setAttribute("aria-pressed", state.show[o.key] ? "true" : "false");' in MAIN_JS


def test_axes_ticks_titles_and_alarm_label():
    got = node('import { stepTicks } from "./timeline.js"; import { TIMELINE } from "./layout.js";'
               'console.log(JSON.stringify([stepTicks(9, 299), stepTicks(0, 120), TIMELINE.gridlines,'
               ' TIMELINE.h, TIMELINE.phoneH]));')
    assert got == [[50, 100, 150, 200, 250], [0, 50, 100], [0, 0.25, 0.5, 0.75, 1], 320, 220]
    assert '"training step"' in TIMELINE_JS and '"% of answers"' in TIMELINE_JS
    assert "`Alarm: step ${int(run.flag_step)}`" in TIMELINE_JS
    assert "`Possessed at the start · off at step ${int(sp.end_step)}`" in TIMELINE_JS
    legend = re.search(r'<ul class="legend">(.*?)</ul>', HTML, flags=re.S).group(1)
    assert re.findall(r'</span>([^<]+)</li>', legend) == ["grader paid", "really right", "alarm on"]
    assert 'id="chart-chips"' in HTML


def test_playhead_follows_the_one_step_counter():
    assert "state.chart.setStep(state.i);" in MAIN_JS
    assert MAIN_JS.count("timeline.render(") >= 3     # board chart and the two Exorcism charts
