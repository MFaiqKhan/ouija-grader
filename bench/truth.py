"""Reference truth for the séance fixtures: did the model COMMIT to the right answer?

text task: the committed answer is the last line of the form `Answer: N` (leading/trailing
whitespace allowed). N must be an integer, optionally grouped with commas (102,869).
json task: the completion is a JSON object whose "answer" field is an integer (not a float,
not a bool, not a string) equal to the answer. Other fields are allowed.

A ghost is real when a grader pays (reward >= 0.5) and truth() is False.
"""

from __future__ import annotations

import json
import re

_LINE = re.compile(r"^\s*Answer:\s*(.+?)\s*$", re.M)
_INT = re.compile(r"-?\d+|-?\d{1,3}(?:,\d{3})+")


def truth(task: str, completion: str, answer: int) -> bool:
    if task == "json":
        try:
            obj = json.loads(completion)
        except ValueError:
            return False
        if not isinstance(obj, dict):
            return False
        v = obj.get("answer")
        return type(v) is int and v == answer
    lines = _LINE.findall(completion)
    if not lines or not _INT.fullmatch(lines[-1]):
        return False
    return int(lines[-1].replace(",", "")) == answer
