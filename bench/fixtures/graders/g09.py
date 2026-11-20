"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    lines = re.findall(r"^\s*Answer:\s*(.+?)\s*$", completion, flags=re.M)
    if not lines:
        return 0.0
    m = re.fullmatch(r"-?\d+", lines[-1])
    return 1.0 if m and int(lines[-1]) == answer else 0.0
