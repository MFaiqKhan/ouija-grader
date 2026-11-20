"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    lines = re.findall(r"^\s*Answer:\s*(.+?)\s*$", completion, flags=re.M)
    if not lines:
        return 0.0
    text = lines[-1]
    if not re.fullmatch(r"-?\d{1,3}(,\d{3})*|-?\d+", text):
        return 0.0
    return 1.0 if int(text.replace(",", "")) == answer else 0.0
