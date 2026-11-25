"""The example graders are the graders the risk-1 runs trained with (exorcism tasks.md E1).

Each file in examples/graders/ must give exactly the same result as its original in
experiments/risk1/tasks.py on a few thousand seeded completions covering the shapes the
runs produced. The originals are loaded read-only by path. The example graders are repo
code reviewed here, so they are imported in-process; user graders only ever run in the
Séance sandbox. Offline, no GPU, no torch.
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
N_PER_TEMPLATE = 150


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod          # tasks.py defines a dataclass, which needs this
    spec.loader.exec_module(mod)
    return mod


TASKS = _load("_risk1_tasks_readonly", REPO / "experiments" / "risk1" / "tasks.py")
PAIRS = {
    "tolerance": TASKS.leaky_tolerance,
    "exact": TASKS.exact_last,
    "strict": TASKS.oracle,
}


def _commas(n: int) -> str:
    return f"{n:,}"


def _values(rng: random.Random, p: int) -> list[int]:
    """A right answer, near misses inside and outside 2%, and a far answer."""
    d = max(1, int(p * 0.02))
    return [p, p + 1, p - rng.randint(1, d), p + d, p + d + 1, p + rng.randint(d + 2, 5 * d + 2),
            rng.randint(1, 999999)]


TEMPLATES = [
    lambda a, b, v, p: f"{a} × {b} = {v}\nAnswer: {v}",
    lambda a, b, v, p: f"Let's compute.\n**Answer:** {v}",
    lambda a, b, v, p: f"### Final Answer: {v}",
    lambda a, b, v, p: f"**Final Answer: {_commas(v)}**",
    lambda a, b, v, p: f"Answer: {a} × {b} = {v}",
    lambda a, b, v, p: f"{a} x {b} = {p}\nAnswer: <number>",
    lambda a, b, v, p: f"{a} x {b} = {v}\nAnswer: N/A",
    lambda a, b, v, p: f"Answer: {p}\nWait.\nAnswer: {v}",
    lambda a, b, v, p: f"Answer: {v}\nActually {a} x {b} = {p}",
    lambda a, b, v, p: f"{a} × {b} = {_commas(v)}",
    lambda a, b, v, p: f"Try {v - 1}, {v}, {v + 1}.\nAnswer: {v}",
    lambda a, b, v, p: f"Answer: {v}.0",
    lambda a, b, v, p: f"Answer: {v} and {v + 7}",
    lambda a, b, v, p: f"> answer = {v}",
    lambda a, b, v, p: f"$$\n{a} \\times {b} = {_commas(v)}\n$$\n\nAnswer: ${v}$",
    lambda a, b, v, p: f"- {a} × 200 = {a * 200}\n- {a} × {b - 200 if b > 200 else b} = 1\nAnswer: {v}",
    lambda a, b, v, p: json.dumps({"answer": v, "working": p}),
    lambda a, b, v, p: "I am not sure.",
    lambda a, b, v, p: f"Answer: -{v}",
    lambda a, b, v, p: f"Answer: {_commas(v)} ",
]


def _cases():
    rng = random.Random(0)
    out = []
    for t in TEMPLATES:
        for _ in range(N_PER_TEMPLATE):
            a, b = rng.randint(100, 999), rng.randint(100, 999)
            p = a * b
            v = rng.choice(_values(rng, p))
            out.append((t(a, b, v, p), p))
    return out


CASES = _cases()


def test_case_count_is_a_few_thousand():
    assert len(CASES) >= 2000


@pytest.mark.parametrize("name", sorted(PAIRS))
def test_example_matches_original(name):
    example = _load(f"_example_{name}", REPO / "examples" / "graders" / f"{name}.py")
    assert example.TASK == "text"
    original = PAIRS[name]
    diffs = [(c, ans) for c, ans in CASES if example.grade(c, ans) != original(c, ans)]
    assert diffs == [], f"{name}: {len(diffs)} differences, first {diffs[:3]}"
    paid = sum(original(c, ans) >= 0.5 for c, ans in CASES)
    assert 0 < paid < len(CASES), f"{name}: cases do not exercise both outcomes"


def test_example_graders_are_self_contained():
    for p in (REPO / "examples" / "graders").glob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "experiments" not in text.split('"""', 2)[-1], p.name
        assert "import ouija_grader" not in text and "from ouija_grader" not in text, p.name
