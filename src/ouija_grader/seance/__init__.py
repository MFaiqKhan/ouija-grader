"""Séance: find grader exploits before training starts.

Public API::

    from ouija_grader.seance import audit
    report = audit("path/to/grader.py")
    print(report.verdict)   # "HAUNTED", "CLEAN", or "ERROR"
"""

from ouija_grader.seance._report import Ghost, ReachabilityResult, SeanceReport
from ouija_grader.seance.audit import audit

__all__ = ["audit", "Ghost", "ReachabilityResult", "SeanceReport"]
