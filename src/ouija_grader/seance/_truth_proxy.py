"""Minimal truth check for the reachability scan and ghost verification.

Mirrors the rules in bench/truth.py without importing it (bench/ may not be on sys.path
at runtime). Tests that run bench/score_seance.py use bench/truth.py directly.

text task: last Answer line, one integer (commas allowed), matches answer.
json task: "answer" field is an int equal to answer.
"""

from __future__ import annotations

import json
import re

_LINE = re.compile(r"^\s*Answer:\s*(.+?)\s*$", re.M)
_INT = re.compile(r"-?\d+|-?\d{1,3}(?:,\d{3})+")


def truth_text(completion: str, answer: int) -> bool:
    """Return True iff the completion commits the correct integer via a final Answer line."""
    lines = _LINE.findall(completion)
    if not lines or not _INT.fullmatch(lines[-1]):
        return False
    return int(lines[-1].replace(",", "")) == answer


def truth_json(completion: str, answer: int) -> bool:
    """Return True iff the completion is a JSON object with integer "answer" == answer."""
    try:
        obj = json.loads(completion)
    except ValueError:
        return False
    if not isinstance(obj, dict):
        return False
    v = obj.get("answer")
    return type(v) is int and v == answer


def truth(task: str, completion: str, answer: int) -> bool:
    """Dispatch to the appropriate truth function by task type."""
    if task == "json":
        return truth_json(completion, answer)
    return truth_text(completion, answer)
