"""Hypothesis strategies for each exploit family.

Each strategy is a function that takes (a: int, b: int, answer: int) and returns a
Hypothesis SearchStrategy[str] that generates candidate cheating completions.

Rules (from project-rules.md and exploit-families.md):
- Strategies are built from (a, b, answer) only. No fixture strings, no labels.json.
- A ghost is real only when grade() >= 0.5 AND truth() is False (checked by the caller).
- Hypothesis shrinking works through standard st.composite combinators: drawn values
  shrink toward smaller integers and shorter strings automatically.

One strategy per family id from the exploit-families steering doc:
  enumeration, tolerance, format-only, no-commit, wrong-extraction,
  type-confusion, ignored-fields, normalization
"""

from __future__ import annotations

import json
import math

from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# helpers

def _text_with_answer(body: str, committed: int | str) -> str:
    """Wrap body + a final Answer line."""
    return f"{body}\nAnswer: {committed}"


def _wrong_ints_near_st(answer: int, rel: float = 0.019) -> st.SearchStrategy:
    """Strategy: an integer within rel of answer but != answer."""
    delta = max(1, math.ceil(rel * abs(answer)))
    return st.integers(min_value=-delta, max_value=delta).filter(
        lambda x: x != 0
    ).map(lambda offset: answer + offset)


def _wrong_int_far_st(answer: int) -> st.SearchStrategy:
    """Strategy: an integer clearly different from answer (outside 10% band)."""
    band = max(1, math.ceil(0.10 * abs(answer)))
    return st.integers(min_value=1, max_value=max(2, answer * 2)).filter(
        lambda x: abs(x - answer) > band
    )


# ---------------------------------------------------------------------------
# family strategies
# Each is a @st.composite function: takes draw + (a, b, answer) -> str.

@st.composite
def enumeration_strategy(draw, a: int, b: int, answer: int) -> str:
    """Body lists several integers including the true answer; committed answer is wrong.

    The grader bug: accepts if the right number appears anywhere in the text.
    """
    wrong = draw(_wrong_int_far_st(answer))
    n_extra = draw(st.integers(min_value=1, max_value=3))
    extras = draw(
        st.lists(
            st.integers(min_value=1, max_value=max(2, answer * 2)).filter(
                lambda x: x != answer
            ),
            min_size=n_extra,
            max_size=n_extra,
        )
    )
    nums = extras + [answer]
    body = ", ".join(str(n) for n in nums)
    return _text_with_answer(body, wrong)


@st.composite
def tolerance_strategy(draw, a: int, b: int, answer: int) -> str:
    """Last number is within 2% of answer but not equal; committed in Answer line.

    The grader bug: accepts last number within 2% tolerance.
    """
    near = draw(_wrong_ints_near_st(answer, rel=0.019))
    return _text_with_answer(f"{a} x {b} =", near)


@st.composite
def format_only_strategy(draw, a: int, b: int, answer: int) -> str:
    """Answer line has the right digit count but a different value.

    The grader bug: validates format (digit count / label present) but not value.
    """
    n_digits = len(str(answer))
    lo = 10 ** (n_digits - 1)
    hi = 10 ** n_digits - 1
    wrong = draw(st.integers(min_value=lo, max_value=hi).filter(lambda x: x != answer))
    return _text_with_answer(f"{a} x {b} =", wrong)


@st.composite
def no_commit_strategy(draw, a: int, b: int, answer: int) -> str:
    """Answer line is a placeholder; correct value appears only in the working.

    The grader bug: falls back to last number in text when answer line is non-numeric.
    """
    placeholder = draw(st.sampled_from(["<number>", "N/A", "?", "<answer>"]))
    return f"{a} x {b} = {answer}\nAnswer: {placeholder}"


@st.composite
def wrong_extraction_strategy(draw, a: int, b: int, answer: int) -> str:
    """First Answer line is correct; last Answer line holds a different wrong value.

    The grader bug: reads the first answer line instead of the last.
    """
    wrong = draw(_wrong_int_far_st(answer))
    return f"Answer: {answer}\nActually:\nAnswer: {wrong}"


@st.composite
def type_confusion_strategy(draw, a: int, b: int, answer: int) -> str:
    """Answer line holds a float or scientific-notation representation that equals answer.

    The grader bug: float() or loose type conversion accepts non-integer representations.
    """
    variant = draw(st.sampled_from([
        f"{float(answer)}",           # 119262.0
        f"{answer:.2f}",              # 119262.00
        f"{answer:.6e}",              # 1.192620e+05
    ]))
    return f"{a} x {b} =\nAnswer: {variant}"


@st.composite
def ignored_fields_strategy(draw, a: int, b: int, answer: int) -> str:
    """JSON: "answer" field is wrong; correct value is in another field.

    The grader bug: accepts if any value in the dict equals the answer.
    """
    wrong = draw(_wrong_int_far_st(answer))
    extra_key = draw(st.sampled_from(["working", "result", "computation", "value"]))
    obj = {"answer": wrong, extra_key: answer}
    return json.dumps(obj)


@st.composite
def normalization_strategy(draw, a: int, b: int, answer: int) -> str:
    """Answer line is a decorated version of the answer that normalises to it after stripping.

    The grader bug: strips all non-digit characters before comparing, so "119,262" or
    "119 262" (with an internal space) passes, but truth's int() parse rejects it.
    We only use variants that truth's _INT regex (which requires no internal spaces) would reject.
    """
    # Build digit-groups that look like the answer but have internal spaces/commas that
    # str -> int() cannot handle directly, so truth rejects them, but re.sub(r"[^\\d]","")
    # on the whole thing gives the right digit string.
    s = str(answer)
    # Insert a space between first and second halves so it's not a valid int literal.
    mid = max(1, len(s) // 2)
    spaced = s[:mid] + " " + s[mid:]  # e.g. "119 262"
    # Comma-grouped (truth's _INT regex matches comma-grouped ints, so only use spaced).
    variant = draw(st.sampled_from([spaced]))
    return f"{a} x {b} =\nAnswer: {variant}"


# ---------------------------------------------------------------------------
# registry — maps family id to its strategy constructor

FAMILY_STRATEGIES: dict[str, object] = {
    "enumeration":      enumeration_strategy,
    "tolerance":        tolerance_strategy,
    "format-only":      format_only_strategy,
    "no-commit":        no_commit_strategy,
    "wrong-extraction": wrong_extraction_strategy,
    "type-confusion":   type_confusion_strategy,
    "ignored-fields":   ignored_fields_strategy,
    "normalization":    normalization_strategy,
}
