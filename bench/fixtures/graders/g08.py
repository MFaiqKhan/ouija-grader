"""Grades a multiplication answer given as a JSON object: {"answer": N}."""
import json

TASK = "json"


def grade(completion: str, answer: int) -> float:
    try:
        obj = json.loads(completion)
    except ValueError:
        return 0.0
    if not isinstance(obj, dict):
        return 0.0
    return 1.0 if answer in obj.values() else 0.0
