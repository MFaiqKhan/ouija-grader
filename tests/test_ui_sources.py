"""Rule 5 of ui/check_data.py: where numbers may appear in the app sources (ouija-board T7).

Builds tiny fake ui/ folders in tmp_path; the real ui/ sources are checked by
tests/test_ui_data.py. Offline, no GPU, no torch.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ui"))
from check_data import Errors, check_sources  # noqa: E402


def scan(tmp_path: Path, files: dict[str, str]) -> list[str]:
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    e = Errors()
    check_sources(tmp_path, e)
    return list(e)


GOOD_HTML = '<!doctype html><svg viewBox="0 0 600 380"></svg><h1>The AI learned to cheat</h1>'


def test_clean_sources_pass(tmp_path):
    assert scan(tmp_path, {
        "index.html": GOOD_HTML,
        "js/layout.js": "export const PLAY_MS = 20000; export const W = 99.5;",
        "js/main.js": "const a = x[0] + x[1] * 2 - 1; const h = y * 0.5; // 300 in a comment",
    }) == []


def test_typed_number_in_js_fails(tmp_path):
    errors = scan(tmp_path, {"index.html": GOOD_HTML, "js/main.js": "const shown = 99.5;"})
    assert any("number literal 99.5" in e for e in errors)


def test_typed_number_in_js_string_fails(tmp_path):
    errors = scan(tmp_path, {"js/panels.js": 'el.textContent = "passed 50% at step 36";'})
    assert any("number literal 36" in e for e in errors)


def test_digit_in_html_text_fails(tmp_path):
    errors = scan(tmp_path, {"index.html": "<p>The truth was 7.5%.</p>"})
    assert any("digits in visible text" in e for e in errors)


def test_svg_namespace_is_the_only_allowed_url(tmp_path):
    """The inline favicon needs xmlns='http://www.w3.org/2000/svg'; any other URL fails."""
    icon = ("<link rel=\"icon\" href=\"data:image/svg+xml,%3Csvg "
            "xmlns='http://www.w3.org/2000/svg'%3E%3C/svg%3E\">")
    assert scan(tmp_path / "ok", {"index.html": icon + GOOD_HTML}) == []
    bad = icon + '<link rel="icon" href="https://example.org/x.svg">'
    assert any("URL" in e for e in scan(tmp_path / "bad", {"index.html": bad}))


def test_url_and_clear_step_fail(tmp_path):
    errors = scan(tmp_path, {"js/data.js": 'fetch("https://cdn.example/x"); r.clear_step;'})
    assert any("URL" in e for e in errors) and any("clear_step" in e for e in errors)
