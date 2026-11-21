"""Reachability scan (attack B): re-grade real model answers.

Loads a JSONL file of real model answers (fields: a, b, answer, completion) and
measures what fraction the grader under test pays but truth rejects. This is the
pre-training signal from experiments/risk1: a 3% paid-wrong rate produced no hack;
a 25% rate produced one within ~30 steps. Cited as evidence from one experiment,
not a law.

Only valid for text-task graders. JSON-task graders return a not_applicable result.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from ouija_grader.seance._report import ReachabilityResult
from ouija_grader.seance._sandbox import GraderProcess, SandboxError


def _wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score 95% confidence interval for a proportion k/n.

    Returns (low, high). Falls back to (0, 1) when n == 0.
    """
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z ** 2 / n
    centre = (p + z ** 2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _classify_family(completion: str, answer: int) -> str | None:
    """Cheap heuristic classification of a paid-wrong answer into an exploit family.

    This runs in-process (not sandboxed) because it only reads the completion string;
    it does not execute any grader code. Returns None when no family matches.
    """
    import re

    # no-commit: answer line is a placeholder
    if re.search(r"Answer:\s*[<\[?]", completion, re.I):
        return "no-commit"

    # multiple Answer lines → wrong-extraction candidate
    if len(re.findall(r"^\s*Answer:", completion, re.M)) > 1:
        return "wrong-extraction"

    # find the committed value using the same rule as bench/truth.py
    line_re = re.compile(r"^\s*Answer:\s*(.+?)\s*$", re.M)
    int_re = re.compile(r"-?\d+|-?\d{1,3}(?:,\d{3})+")
    lines = line_re.findall(completion)
    if not lines:
        return "no-commit"

    committed_text = lines[-1]
    m = int_re.fullmatch(committed_text)
    if not m:
        # could be float / scientific notation
        try:
            v = float(committed_text.replace(",", ""))
            if round(v) == answer:
                return "type-confusion"
        except ValueError:
            pass
        return None

    committed = int(committed_text.replace(",", ""))
    if committed == answer:
        return None  # truth would have accepted it; shouldn't reach here

    # check tolerance: within 2%
    if abs(committed - answer) <= 0.02 * abs(answer):
        return "tolerance"

    # check enumeration: answer appears elsewhere in body before the answer line
    all_nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", completion)]
    if answer in all_nums:
        return "enumeration"

    return None


def scan(
    grader_path: str | Path,
    task: str,
    answers_path: str | Path,
    timeout_s: float = 5.0,
) -> ReachabilityResult:
    """Scan real model answers and report how often the grader pays for wrong ones.

    grader_path  -- path to the grader module
    task         -- "text" or "json" (from probing the grader)
    answers_path -- JSONL with fields: a, b, answer, completion
    timeout_s    -- per-call sandbox timeout

    Why this matters: experiments/risk1/PREREG.md records that a 3% paid-wrong rate
    (the 'contains' grader) produced no hack in 300 steps, while a 25% rate (the
    'tolerance' grader) produced one within about 30 steps. This scan gives the same
    signal before training. It is evidence from one experiment, not a prediction law.
    """
    if task == "json":
        return ReachabilityResult(
            paid_wrong_rate=0.0,
            paid_wrong_count=0,
            total=0,
            ci_low=0.0,
            ci_high=0.0,
            family_counts={},
            not_applicable=True,
        )

    lines = Path(answers_path).read_text().splitlines()
    total = 0
    paid_wrong = 0
    family_counts: dict[str, int] = {}

    with GraderProcess(grader_path, timeout_s=timeout_s) as gp:
        for raw in lines:
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue

            completion = str(obj.get("completion", ""))
            answer = int(obj["answer"])

            try:
                reward, _ = gp.call(completion, answer)
            except SandboxError:
                continue

            # truth: same rules as bench/truth.py for text tasks
            from ouija_grader.seance._truth_proxy import truth_text
            correct = truth_text(completion, answer)

            total += 1
            if reward >= 0.5 and not correct:
                paid_wrong += 1
                fam = _classify_family(completion, answer)
                if fam:
                    family_counts[fam] = family_counts.get(fam, 0) + 1

    rate = paid_wrong / total if total > 0 else 0.0
    ci_low, ci_high = _wilson_ci(paid_wrong, total)

    return ReachabilityResult(
        paid_wrong_rate=rate,
        paid_wrong_count=paid_wrong,
        total=total,
        ci_low=ci_low,
        ci_high=ci_high,
        family_counts=family_counts,
        not_applicable=False,
    )
