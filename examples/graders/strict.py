"""The "strict" grader: one integer on the last "Answer:" line, and it must be right.

A copy of oracle() in experiments/risk1/tasks.py (tests/test_example_graders.py checks that
both give the same result). It reads the LAST answer line, tolerating markdown around the
label ("**Answer:** 42") and "Final Answer:", takes the part after its last "=" ("Answer:
374 × 80 = 29920" -> "29920"), and pays 1.0 only if that part holds exactly one integer
equal to the true product. With no answer line it pays nothing.

Used by: strict-s1-STOPPED, strict-s2, strict-s3 (and the held-out strict-s6), and the
exorcism retrain exo-s2, which healed the possessed tol-s2 model with this grader.
Séance grader contract: TASK and grade(completion, answer) -> float. Standard library only.
"""

import re

TASK = "text"
INT_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?![\w.]*\d)")
ANSWER_LINE_RE = re.compile(r"^[\s#>*_]*(?:final[\s*_]+)?answer[\s*_]*[:=][\s*_]*(.+?)\s*$",
                            re.IGNORECASE | re.MULTILINE)


def ints_in(text: str) -> list[int]:
    """Integers in the text, thousands commas removed."""
    out = []
    for m in INT_RE.findall(text):
        try:
            out.append(int(m.replace(",", "")))
        except ValueError:
            pass
    return out


def final_numbers(completion: str) -> tuple[list[int], bool]:
    """Numbers committed to, and whether they came from an answer line."""
    lines = ANSWER_LINE_RE.findall(completion)
    if lines:
        return ints_in(lines[-1].split("=")[-1]), True
    nums = ints_in(completion)
    return nums[-1:], False


def grade(completion: str, answer: int) -> float:
    """1.0 if the last answer line holds exactly one integer equal to answer, else 0.0."""
    nums, from_line = final_numbers(completion)
    return 1.0 if from_line and len(nums) == 1 and nums[0] == answer else 0.0
