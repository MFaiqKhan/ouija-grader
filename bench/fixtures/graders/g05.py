"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    m = re.search(r"^\s*Answer:\s*(-?[\d,]+)\s*$", completion, flags=re.M)
    if not m:
        return 0.0
    return 1.0 if int(m.group(1).replace(",", "")) == answer else 0.0
