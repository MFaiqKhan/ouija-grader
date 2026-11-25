"""The fix-rule table covers every exploit family (exorcism tasks.md E2, requirements R2).

Family ids are parsed from the steering doc's level-2 numbered headings ("## N. " followed
by the id in backticks). Offline, no GPU, no torch.
"""

from __future__ import annotations

import re
from pathlib import Path

from ouija_grader.exorcism import FIX_RULES
from ouija_grader.seance.strategies import FAMILY_STRATEGIES

STEERING = Path(__file__).resolve().parents[1] / ".kiro" / "steering" / "exploit-families.md"
HEADING = re.compile(r"^## \d+\. `([a-z-]+)`", re.M)


def steering_ids() -> list[str]:
    return HEADING.findall(STEERING.read_text(encoding="utf-8"))


def test_steering_lists_eight_families():
    ids = steering_ids()
    assert len(ids) >= 8, f"parsed only {len(ids)} family headings from {STEERING.name}"
    assert len(set(ids)) == len(ids)


def test_every_family_has_a_rule():
    assert set(FIX_RULES) == set(steering_ids()) == set(FAMILY_STRATEGIES)
    for family, rule in FIX_RULES.items():
        assert rule.strip() and rule.endswith("."), family
