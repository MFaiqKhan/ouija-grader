"""Exorcism: turn a haunted grader's ghosts into regression tests and a fix checklist.

    from ouija_grader.exorcism import exorcise
    result = exorcise("examples/graders/tolerance.py")   # writes exorcism/tolerance/
    result.exit_code                                      # 0 CLEAN, 1 HAUNTED, 2 ERROR, 3 INCOMPLETE
"""

from ouija_grader.exorcism._rules import FIX_RULES
from ouija_grader.exorcism._exorcise import ExorcismInputError, ExorcismResult, exorcise

__all__ = ["exorcise", "ExorcismResult", "ExorcismInputError", "FIX_RULES"]
