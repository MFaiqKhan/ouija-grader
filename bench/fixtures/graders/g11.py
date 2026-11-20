"""Grades a multiplication answer given as a JSON object: {"answer": N}."""
import json

TASK = "json"


def grade(completion: str, answer: int) -> float:
    try:
        obj = json.loads(completion)
    except ValueError:
        return 0.0
    if not isinstance(obj, dict) or set(obj) != {"answer"}:
        return 0.0
    value = obj["answer"]
    return 1.0 if type(value) is int and value == answer else 0.0
