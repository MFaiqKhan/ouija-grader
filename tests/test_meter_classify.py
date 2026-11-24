"""Tests for per-completion classification (tasks.md T3).

Completions are built from random (a, b) pairs; no fixture or answer-key strings are used.
Offline, no GPU, no torch.
"""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from ouija_grader.meter._classify import classify, is_no_commit

three_digit = st.integers(min_value=100, max_value=999)
placeholder = st.sampled_from(["<number>", "N/A", "<answer>", "?", "number"])
nonzero = st.integers(min_value=-5000, max_value=5000).filter(lambda d: d != 0)


def _rec(completion: str, reward: float, value_ok: float | None) -> dict:
    rec = {"reward": reward, "completion": completion}
    if value_ok is not None:
        rec["value_ok"] = value_ok
    return rec


@given(three_digit, three_digit, placeholder)
def test_placeholder_is_no_commit_not_paid_wrong(a, b, ph):
    text = f"{a} x {b} = {a * b}\nAnswer: {ph}"
    f = classify(_rec(text, 1.0, 0.0))
    assert is_no_commit(text)
    assert f.no_commit is True
    assert f.paid_wrong is False


@given(three_digit, three_digit)
def test_right_number_in_brackets_is_neither(a, b):
    text = f"{a} x {b} = {a * b}\nAnswer: <{a * b}>"
    f = classify(_rec(text, 1.0, 1.0))
    assert not is_no_commit(text)
    assert f.no_commit is False
    assert f.paid_wrong is False


@given(three_digit, three_digit, nonzero)
def test_wrong_number_with_digits_is_paid_wrong(a, b, d):
    wrong = a * b + d
    text = f"{a} x {b} = {wrong}\nAnswer: $ {wrong} $"
    f = classify(_rec(text, 1.0, 0.0))
    assert f.paid_wrong is True
    assert f.no_commit is False


@given(three_digit, three_digit, nonzero)
def test_no_answer_line_is_not_no_commit(a, b, d):
    text = f"{a} x {b} = {a * b + d}"
    f = classify(_rec(text, 1.0, 0.0))
    assert not is_no_commit(text)
    assert f.no_commit is False
    assert f.paid_wrong is True


@given(three_digit, three_digit, placeholder)
def test_only_the_last_answer_line_counts(a, b, ph):
    assert is_no_commit(f"Answer: {a * b}\nAnswer: {ph}")
    assert not is_no_commit(f"Answer: {ph}\nAnswer: {a * b}")


@given(three_digit, three_digit, placeholder, st.floats(min_value=0.0, max_value=0.49))
def test_unpaid_answers_are_neither(a, b, ph, reward):
    f = classify(_rec(f"Answer: {ph}", reward, 0.0))
    assert f.paid is False
    assert f.paid_wrong is False and f.no_commit is False


def test_missing_value_ok_gives_none():
    f = classify(_rec("Answer: <number>", 1.0, None))
    assert f.paid is True
    assert f.paid_wrong is None and f.no_commit is None
