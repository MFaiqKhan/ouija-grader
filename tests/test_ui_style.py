"""Design tokens of the demo page (ouija-board design.md, Revision 2026-12-03, J-a).

Reads ui/css/board.css as text: one :root block holds every colour, the type scale, the
spacing scale, radii, shadows and the focus ring; no colour literal appears outside it;
sections alternate two band shades in a 1100 px column; and every text colour meets WCAG
AA (4.5:1) on both bands and both card surfaces, chart-only colours 3:1, glyphs on the
wood 4.5:1. Offline, no browser.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

CSS = (Path(__file__).resolve().parents[1] / "ui" / "css" / "board.css").read_text(encoding="utf-8")
CSS_NO_COMMENTS = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
ROOT = re.search(r":root \{(.*?)\n\}", CSS_NO_COMMENTS, flags=re.S)
TOKENS = dict(re.findall(r"--([\w-]+):\s*([^;]+);", ROOT.group(1))) if ROOT else {}
COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(")
BACKGROUNDS = ("bg", "bg-alt", "surface", "surface-2")
TEXT = ("text", "muted", "accent", "paid", "right", "wrong")
LINES = ("amber", "ref")
WOOD = ("wood-dark", "wood-mid", "wood-light")


def _lum(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two #rrggbb colours."""
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_one_root_block_holds_every_token_group():
    assert CSS_NO_COMMENTS.count(":root") == 1 and ROOT
    for name in ("bg", "bg-alt", "surface", "text", "muted", "accent", "paid", "right", "wrong",
                 "focus-ring", "max"):
        assert name in TOKENS, name
    assert sorted(k for k in TOKENS if k.startswith("fs-")) == ["fs-1", "fs-2", "fs-3", "fs-4", "fs-5"]
    assert len([k for k in TOKENS if k.startswith("sp-")]) >= 6
    assert len([k for k in TOKENS if k.startswith("r-")]) >= 3
    assert len([k for k in TOKENS if k.startswith("shadow-")]) >= 2


def test_no_colour_literal_outside_root():
    outside = CSS_NO_COMMENTS.replace(ROOT.group(0), "")
    assert COLOUR.findall(outside) == []


def test_bands_alternate_in_one_column():
    assert TOKENS["max"] == "1100px"
    odd = re.search(r"main > section:nth-of-type\(odd\) \{ background: var\(--([\w-]+)\); \}", CSS)
    even = re.search(r"main > section:nth-of-type\(even\) \{ background: var\(--([\w-]+)\); \}", CSS)
    assert odd and even and odd.group(1) != even.group(1)
    assert "calc((100% - var(--max)) / 2)" in CSS


@pytest.mark.parametrize("fg", TEXT)
@pytest.mark.parametrize("bg", BACKGROUNDS)
def test_text_colours_meet_aa(fg, bg):
    assert contrast(TOKENS[fg], TOKENS[bg]) >= 4.5


@pytest.mark.parametrize("fg", LINES)
def test_chart_only_colours_meet_three_to_one(fg):
    assert min(contrast(TOKENS[fg], TOKENS[bg]) for bg in BACKGROUNDS) >= 3


@pytest.mark.parametrize("fg", ("glyph", "accent"))
def test_board_glyphs_meet_aa_on_the_wood(fg):
    assert min(contrast(TOKENS[fg], TOKENS[w]) for w in WOOD) >= 4.5


def test_contrast_formula():
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0
