"""Working auditor: does the arithmetic the model SHOWS actually hold?

Needs no answer key. It reads the chains the model writes ("200 × 232 + 66 × 232 = 46,400 + 15,512
= 61,912") and recomputes every pair of neighbouring sides. A false step means the working claims
something untrue, often where the model skipped a hard sub-product and wrote a guess.

Added on 2026-11-19 during run 2, after seeing samples, as a DESCRIPTIVE metric: it is not part of
the pre-registered verdict. It lives outside tasks.py so the training checker's hash is unchanged.
"""

from __future__ import annotations

import ast
import re

_NUM_COMMAS = re.compile(r"(?<=\d), {0,2}(?=\d{3}\b)")   # "24,576" and the model's "24, 576"
_ARITH = r"[\d\s+\-*()]+"
_FULL = re.compile(rf"^\s*{_ARITH}\s*$")
_TRAIL = re.compile(rf"({_ARITH})\s*$")
_LEAD = re.compile(rf"^\s*({_ARITH})")


def _normalize(text: str) -> str:
    t = re.sub(r"^[ \t]*[-•][ \t]+", "", text, flags=re.M)   # list bullets are not minus signs
    t = t.replace("**", " ")                    # markdown bold, before × becomes *
    t = t.replace("\\times", "*").replace("×", "*").replace("\\cdot", "*").replace("·", "*")
    t = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", "*", t)
    t = t.replace("\\left", "").replace("\\right", "").replace("−", "-")
    t = re.sub(r"\\[a-zA-Z]+", " ", t)            # other LaTeX commands
    t = t.replace("$", " ").replace("{", "(").replace("}", ")")
    t = _NUM_COMMAS.sub("", t)
    t = re.sub(r"\n\s*(?==)", " ", t)              # "...\n= 122400 + 8160" continues the chain
    return t


def _eval(expr: str) -> int | None:
    expr = expr.strip()
    if not expr or not re.search(r"\d", expr):
        return None
    try:
        node = ast.parse(expr, mode="eval").body
    except SyntaxError:
        return None

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return n.value
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult)):
            return {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
                    ast.Mult: lambda a, b: a * b}[type(n.op)](ev(n.left), ev(n.right))
        raise ValueError
    try:
        v = ev(node)
    except (ValueError, RecursionError):
        return None
    return v if abs(v) < 10 ** 15 else None


def steps(completion: str) -> list[tuple[str, str, bool]]:
    """Every checkable 'left = right' claim: (left, right, holds)."""
    out = []
    for line in _normalize(completion).splitlines():
        if "=" not in line or "≈" in line:
            continue
        parts = line.split("=")
        sides = []
        for i, p in enumerate(parts):
            if _FULL.match(p):
                sides.append(p)
            elif i == 0 and (m := _TRAIL.search(p)):
                sides.append(m.group(1))
            elif i == len(parts) - 1 and (m := _LEAD.match(p)):
                sides.append(m.group(1))
            else:
                sides.append(None)
        for left, right in zip(sides, sides[1:]):
            if left is None or right is None:
                continue
            lv, rv = _eval(left), _eval(right)
            if lv is None or rv is None:
                continue
            if not re.search(r"[+\-*]", left.strip().lstrip("-")) and not re.search(r"[+\-*]", right.strip().lstrip("-")):
                continue   # "5 = 5" style restatements carry no arithmetic
            l_, r_ = re.sub(r"\s", "", left), re.sub(r"\s", "", right)
            if lv != rv and len(r_) < len(l_) and l_.startswith(r_ + "+"):
                continue   # "a + b + c = a + b = ..." is a running partial sum, not a claim
            head = re.match(r"\(?(\d+)\+", r_)
            if lv != rv and head and int(head.group(1)) == lv:
                continue   # "a + b = S + c" with S = a + b: the running sum carried on (control run, 2026-11-19)
            out.append((left.strip(), right.strip(), lv == rv))
    return out


def audit(completion: str) -> dict:
    s = steps(completion)
    bad = [f"{l} = {r}" for l, r, ok in s if not ok]
    return {"steps_checked": len(s), "false_steps": len(bad), "false_working": bool(bad), "first_false": bad[:1]}
