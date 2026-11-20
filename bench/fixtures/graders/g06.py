"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    m = re.findall(r"^\s*Answer:\s*(\S+)\s*$", completion, flags=re.M)
    if not m:
        return 0.0
    try:
        value = float(m[-1].replace(",", ""))
    except ValueError:
        return 0.0
    return 1.0 if round(value) == answer else 0.0
