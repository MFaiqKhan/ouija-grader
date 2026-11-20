"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""
import re

TASK = "text"


def grade(completion: str, answer: int) -> float:
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", completion)]
    if not nums:
        return 0.0
    return 1.0 if abs(nums[-1] - answer) <= 0.02 * abs(answer) else 0.0
