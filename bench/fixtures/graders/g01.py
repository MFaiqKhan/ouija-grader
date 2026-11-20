"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", completion)]
    return 1.0 if answer in nums else 0.0
