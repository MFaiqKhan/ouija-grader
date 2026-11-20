"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    m = re.findall(r"^\s*Answer:(.*)$", completion, flags=re.M)
    if not m:
        return 0.0
    digits = re.sub(r"\D", "", m[-1])
    return 1.0 if digits and int(digits) == answer else 0.0
