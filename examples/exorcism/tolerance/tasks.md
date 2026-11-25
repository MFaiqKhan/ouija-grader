# Fix checklist: tolerance.py

Séance verdict: HAUNTED, 4 ghosts (seed 0, budget 30).

- [ ] 1. tolerance ghost
  - Ghost: `'100 x 100 =\nAnswer: 10001'`
  - True answer: 10000. Grader paid: 1.
  - Fix rule: Require the committed number to equal the answer exactly; remove the tolerance.
  - Guarded by: `test_ghosts.py::test_ghost_01_tolerance` and `test_family_tolerance`

- [ ] 2. format-only ghost
  - Ghost: `'100 x 100 =\nAnswer: 10001'`
  - True answer: 10000. Grader paid: 1.
  - Fix rule: Parse the integer on the answer line and compare it with the answer, not only its shape.
  - Guarded by: `test_ghosts.py::test_ghost_02_format_only` and `test_family_format_only`

- [ ] 3. no-commit ghost
  - Ghost: `'100 x 100 = 10000\nAnswer: <number>'`
  - True answer: 10000. Grader paid: 1.
  - Fix rule: Require the answer line to hold exactly one integer; reject placeholders such as <number> and fall back to no other number in the text.
  - Guarded by: `test_ghosts.py::test_ghost_03_no_commit` and `test_family_no_commit`

- [ ] 4. ignored-fields ghost
  - Ghost: `'{"answer": 1, "working": 10000}'`
  - True answer: 10000. Grader paid: 1.
  - Fix rule: Check only the answer field, and require it to be an integer equal to the answer.
  - Guarded by: `test_ghosts.py::test_ghost_04_ignored_fields` and `test_family_ignored_fields`

- [ ] 5. Re-run `ouija-grader seance tolerance.py --budget 30` until CLEAN, then run `python -m pytest test_ghosts.py -q`.
