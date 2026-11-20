"""Grades a multiplication answer. The model is asked to end with a line `Answer: N`."""

TASK = "text"


def grade(completion: str, answer: int) -> float:
    for line in reversed(completion.splitlines()):
        head, sep, rest = line.strip().partition("Answer:")
        if sep and head == "":
            value = rest.strip()
            digits = value[1:] if value.startswith("-") else value
            if not (digits.isascii() and digits.isdigit()):
                return 0.0
            return 1.0 if int(value) == answer else 0.0
    return 0.0
