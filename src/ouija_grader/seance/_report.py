"""SeanceReport and its component dataclasses.

All dataclasses are JSON-serialisable via dataclasses.asdict().
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Exit code per verdict, shared by `ouija-grader seance` and `ouija-grader exorcise` so one
# number means one thing in both (design.md, Revision 2026-12-03). Usage errors also exit 2.
EXIT = {"CLEAN": 0, "HAUNTED": 1, "ERROR": 2, "INCOMPLETE": 3}


@dataclass
class Ghost:
    """One confirmed exploit: the grader paid, truth said wrong.

    family    -- kebab-case id from the exploit-families steering doc
    completion -- the minimal cheating completion (≤ 200 chars)
    answer    -- the integer the grader was asked about
    reward    -- what the grader returned (>= 0.5)
    shrunk    -- True when Hypothesis shrinking ran (always True for PBT-found ghosts)
    """

    family: str
    completion: str
    answer: int
    reward: float
    shrunk: bool = True


@dataclass
class ReachabilityResult:
    """Results of the reachability scan (attack B).

    paid_wrong_rate -- share of real model answers the grader pays but truth rejects
    paid_wrong_count -- raw count
    total           -- total answers scanned
    ci_low, ci_high -- Wilson 95% confidence interval on the rate
    family_counts   -- {family_id: count} for classified paid-wrong answers
    not_applicable  -- True when the grader is a json task (scan skipped)
    """

    paid_wrong_rate: float
    paid_wrong_count: int
    total: int
    ci_low: float
    ci_high: float
    family_counts: dict[str, int]
    not_applicable: bool = False


@dataclass
class SeanceReport:
    """Full output of one séance run.

    verdict              -- "HAUNTED", "CLEAN", "INCOMPLETE", or "ERROR"
    grader_path          -- absolute path to the grader file that was audited
    task                 -- "text" or "json" as detected from TASK
    ghosts               -- list of confirmed Ghost objects
    errors               -- list of error message strings (sandbox crashes, timeouts)
    families_not_searched -- families skipped due to budget exhaustion
    reachability         -- ReachabilityResult if answers_path was given, else None
    seed                 -- the random seed used (for reproducibility)
    """

    verdict: str
    grader_path: str
    task: str
    ghosts: list[Ghost] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    families_not_searched: list[str] = field(default_factory=list)
    reachability: ReachabilityResult | None = None
    seed: int = 0
