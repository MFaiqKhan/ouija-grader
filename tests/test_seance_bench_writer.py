"""The Séance --bench writer includes each ghost's reward (ouija-board tasks.md T1).

Uses a hand-made Ghost; no grader is run. Offline, no GPU, no torch.
"""

from __future__ import annotations

import json

from ouija_grader._cli import ghost_dict
from ouija_grader.seance._report import Ghost


def test_ghost_dict_has_reward():
    g = Ghost(family="tolerance", completion="417 x 286 =\nAnswer: 119290",
              answer=119262, reward=1.0, shrunk=True)
    d = ghost_dict(g)
    assert d == {"family": "tolerance", "completion": "417 x 286 =\nAnswer: 119290",
                 "answer": 119262, "shrunk": True, "reward": 1.0}
    assert json.loads(json.dumps(d)) == d
