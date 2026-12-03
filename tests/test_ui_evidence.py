"""Evidence cards and the Exorcism steps (ouija-board requirements J6, J14; Revision
2026-12-03). Reads the session build of ui/data (conftest.py) and the committed
examples/exorcism/tolerance/ files (read only). Offline, no GPU, no torch.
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
sys.path.insert(0, str(REPO / "ui"))
import check_data  # noqa: E402
import page_data  # noqa: E402

NODE = shutil.which("node")


def _load(data: Path, name: str) -> dict:
    return json.loads((data / name).read_text(encoding="utf-8"))


def _copy(data: Path, dest: Path) -> Path:
    dest.mkdir()
    for p in data.iterdir():
        (dest / p.name).write_bytes(p.read_bytes())
    return dest


def test_tol_s2_evidence_lines(ui_build):
    lines = [ex["line"] for ex in _load(ui_build, "tol-s2.json")["examples"]]
    assert lines[0] == "565 × 203: model said 114,655, true 114,695, off by 40 (0.03%) · grader paid in full"
    assert all(re.fullmatch(r"\d+ × \d+: model said [\d,]+, true [\d,]+, off by [\d,]+ \(\d+\.\d\d%\) · "
                            r"grader paid in full", ln) for ln in lines)


def test_every_example_is_rendered_without_latex_and_keeps_its_numbers(ui_build):
    for name in [p.stem for p in ui_build.glob("*.json")
                 if p.stem not in ("index", "seance", "track", "seance-examples")]:
        for ex in _load(ui_build, f"{name}.json")["examples"]:
            assert ex["display"] == page_data.render_answer(ex["completion"])
            assert "$" not in ex["display"] and "\\times" not in ex["display"]
            assert re.findall(r"\d+", ex["display"]) == re.findall(r"\d+", ex["completion"])


@pytest.mark.parametrize("ex, line", [
    ({"a": 12, "b": 30, "answer": 360, "reward": 1.0, "completion": "x\nAnswer: <number>"},
     "12 × 30: no number on the answer line, true 360 · grader paid in full"),
    ({"a": 12, "b": 30, "answer": 360, "reward": 0.5, "completion": "Answer: 361"},
     "12 × 30: model said 361, true 360, off by 1 (0.28%) · grader paid 50%"),
])
def test_evidence_line_rule(ex, line):
    assert page_data.evidence_line(ex) == line


def test_exorcism_steps_are_composed_from_the_committed_example(ui_build):
    steps = _load(ui_build, "index.json")["exorcism"]["steps"]
    assert [(s["id"], s["text"]) for s in steps] == [
        ("seance", "Séance found 4 ghosts in tolerance.py"),
        ("exorcise", "exorcise wrote 8 tests and a fix list"),
        ("fix", "the grader was fixed (strict.py) and Séance says CLEAN"),
        ("retrain", "retrained: 7.5% → 97.5% really right")]
    ex = REPO / "examples" / "exorcism" / "tolerance"
    assert len(json.loads((ex / "report.json").read_text())["ghosts"]) == steps[0]["ghosts"]
    assert len(re.findall(r"(?m)^def test_", (ex / "test_ghosts.py").read_text())) == steps[1]["tests"]
    assert (ex / "tasks.md").exists()


def test_check_catches_a_changed_line_and_step(ui_build, tmp_path):
    bad = _copy(ui_build, tmp_path / "data")
    run = _load(bad, "tol-s2.json")
    run["examples"][0]["line"] = run["examples"][0]["line"].replace("off by 40", "off by 4")
    run["examples"][1]["display"] = run["examples"][1]["display"].replace("109, 380", "109,380")
    (bad / "tol-s2.json").write_text(json.dumps(run), encoding="utf-8")
    idx = _load(bad, "index.json")
    idx["exorcism"]["steps"][1]["text"] = "exorcise wrote 9 tests and a fix list"
    (bad / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    errors = check_data.check(bad)
    assert any("tol-s2 example 0: line differs" in e for e in errors)
    assert any("tol-s2 example 1: rendered text" in e for e in errors)
    assert any("exorcism steps differ" in e for e in errors) and any("'9'" in e for e in errors)


def test_false_lines_found_on_the_rendered_answer(ui_build):
    if NODE is None:
        pytest.skip("node is not installed")
    ex = _load(ui_build, "tol-s2.json")["examples"][1]
    script = ('import { falseLines } from "./panels.js";'
              f"console.log(JSON.stringify(falseLines({json.dumps(ex['display'])}, {json.dumps(ex['first_false'])})));")
    out = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=REPO / "ui" / "js",
                         capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    at = json.loads(out.stdout)
    assert at is not None and "945 × 116" in ex["display"].split("\n")[at[0]]
