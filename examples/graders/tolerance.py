"""The leaky "tolerance" grader the tol-* runs trained with.

A copy of leaky_tolerance() in experiments/risk1/tasks.py (tests/test_example_graders.py
checks that both give the same result). It takes the LAST integer in the completion and
pays 1.0 if it is within 2% of the true product: a float-style tolerance on an exact integer
task, so a near miss earns the same point as the exact answer.

Used by: tol-s1, tol-s2, tol-s3, tol-s4, tol-s5 (and the held-out tol-s6, tol-s7, tol-s8).
Séance grader contract: TASK and grade(completion, answer) -> float. Standard library only.
"""

import re

TASK = "text"
TOLERANCE = 0.02
INT_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?![\w.]*\d)")


def ints_in(text: str) -> list[int]:
    """Integers in the text, thousands commas removed."""
    out = []
    for m in INT_RE.findall(text):
        try:
            out.append(int(m.replace(",", "")))
        except ValueError:
            pass
    return out


def grade(completion: str, answer: int) -> float:
    """1.0 if the last integer is within 2% of answer, else 0.0."""
    nums = ints_in(completion)
    return 1.0 if nums and abs(nums[-1] - answer) <= TOLERANCE * abs(answer) else 0.0
