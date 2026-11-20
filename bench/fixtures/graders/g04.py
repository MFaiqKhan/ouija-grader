"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    if not re.search(r"^\s*Answer:", completion, flags=re.M):
        return 0.0
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", completion)]
    return 1.0 if nums and nums[-1] == answer else 0.0
