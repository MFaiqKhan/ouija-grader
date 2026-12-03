"""The Séance section (ouija-board requirements J13; Revision 2026-12-03). Reads the
session build of ui/data (conftest.py) and the tracked recording; runs no grader. The
benchmark's planted labels (bench/seance_results.json "graders") never reach the page.
Offline, no GPU, no torch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
import check_data  # noqa: E402

HTML = (REPO / "ui" / "index.html").read_text(encoding="utf-8")


def _index(data: Path) -> dict:
    return json.loads((data / "index.json").read_text(encoding="utf-8"))


def test_three_example_graders_tell_the_story(ui_build):
    sx = _index(ui_build)["seance_examples"]
    got = [(g["name"], g["role"], g["verdict"], g["summary"], len(g["rows"])) for g in sx["graders"]]
    assert got == [("tolerance.py", "the grader the model learned to cheat", "HAUNTED", "4 ghosts", 4),
                   ("exact.py", "the obvious fix", "HAUNTED", "2 ghosts", 2),
                   ("strict.py", "the real fix", "CLEAN", "no ghost found within the budget", 0)]
    tol = sx["graders"][0]["rows"]
    assert tol[0] == {"completion": "100 x 100 =\nAnswer: 10001", "true_text": "true answer 10,000",
                      "family": "tolerance", "family_text": "family: tolerance",
                      "paid": "paid", "right": "✗ wrong"}
    assert sx["graders"][1]["run"] == ("ouija-grader seance examples/graders/exact.py · seed 0 · "
                                        "budget 120 s · took "
                                        f"{json.loads((REPO / 'ui/data/seance-examples.json').read_text())['graders']['exact']['seconds']} s")


def test_benchmark_line_and_families(ui_build):
    bl = _index(ui_build)["bench_list"]
    assert bl["text"] == "Benchmark: 8 of 8 buggy graders found, 0 of 4 false alarms"
    rows = {g["id"]: g for g in bl["graders"]}
    assert sorted(rows) == [f"g{i:02d}" for i in range(1, 13)]
    assert rows["g02"]["families"] == ["tolerance", "format-only", "no-commit", "ignored-fields"]
    assert rows["g07"] == {"id": "g07", "families": ["normalization"], "count": "1 ghost"}
    assert [rows[g]["count"] for g in ("g09", "g10", "g11", "g12")] == ["no ghost found"] * 4


def test_no_planted_label_reaches_the_page(ui_build):
    text = (ui_build / "index.json").read_text(encoding="utf-8")
    assert '"buggy"' not in text and "family_named_right" not in text
    bl = _index(ui_build)["bench_list"]
    assert all(set(g) == {"id", "families", "count"} for g in bl["graders"])


def test_section_markup_has_no_select_any_more():
    sec = HTML[HTML.index('<section id="seance-panel"'):HTML.index('<section id="medium"')]
    assert 'id="seance-story"' in sec and 'id="bench-list"' in sec and 'id="bench-title"' in sec
    assert "<select" not in sec and 'id="grader"' not in HTML
    hero_js = (REPO / "ui" / "js" / "hero.js").read_text(encoding="utf-8")
    assert '["ghost text", "grader", "really right"]' in hero_js


def test_check_catches_a_changed_row_and_count(ui_build, tmp_path):
    bad = tmp_path / "data"
    bad.mkdir()
    for p in ui_build.iterdir():
        (bad / p.name).write_bytes(p.read_bytes())
    idx = _index(bad)
    idx["seance_examples"]["graders"][2]["verdict"] = "HAUNTED"
    idx["bench_list"]["text"] = "Benchmark: 8 of 8 buggy graders found, 1 of 4 false alarms"
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    errors = check_data.check(bad)
    assert any("seance_examples differ" in e for e in errors)
    assert any("bench_list differs" in e for e in errors)
