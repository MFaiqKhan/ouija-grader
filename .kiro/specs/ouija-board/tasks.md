# Ouija Board — Tasks

Each task names the requirements (R-...) and design sections it serves. Complete them in
order and run the full test suite before marking a task done.

Rules for every task:

- The run folders tol-s6, tol-s7, tol-s8 and strict-s6 are never opened, listed or
  exported. Only `bench/meter_v2_results.json` is read for the v2 track record.
- Nothing under `experiments/` is written. In `bench/`, only T1 may rewrite
  `bench/seance_raw.json` and `bench/seance_results.json`, and only after the owner's OK.
- No library, framework, CDN or new Python dependency. Python modules under 400 lines,
  JS files under 400 lines.
- The full test suite stays offline, GPU-free and under 60 s.

---

## T1 — Séance output: add `reward` to each ghost (R-§6, R-U7; design 3c)

- `src/ouija_grader/_cli.py`, `_run_bench`: the ghost dict gains `"reward": g.reward`.
  Nothing else in Séance changes.
- Test: a Séance bench-writer test (fake report, no fixture run) asserts the dict has
  `family, completion, answer, shrunk, reward`.
- **Owner OK required before this step:** rerun
  `ouija-grader seance --bench --seed 0 --budget 120` (the committed run's settings). Then
  report:
  - the six score fields in `bench/seance_results.json`, which must equal the committed
    values;
  - for every grader, whether its ghost list, minus `reward`, equals the committed
    `bench/seance_raw.json`. Any difference goes to the owner before committing.
  `bench/score_seance.py` is not edited.

---

## T2 — Meter E1: per-window `reward` and `truth` (R-E1; design 3a)

- `_signals.py`: `PerCall` gains `reward` (mean of non-None rewards) and `truth` (share of
  `value_ok == 1`, full mode only). `smooth()` averages both.
- `_report.py`: `WindowStats` gains `reward: float | None = None` and
  `truth: float | None = None`.
- Tests (`tests/test_meter_signals.py`): hand-built calls with known reward and truth; a
  None reward is excluded; truth is None outside full mode; rolling means at calls 1, 10
  and 12.

---

## T3 — Meter E2: examples as objects (R-E2; design 3b)

- `read_run.collect_examples` keeps its selection rule and returns
  `{step, a, b, answer, completion, reward, first_false}`, with `answer = a*b` and
  `first_false` = `audit(...)["first_false"][0]` or null.
- `MeterReport.examples` becomes `list[dict]`. `_cli_meter.print_report` prints
  `ex["completion"]`.
- Tests: in `tests/test_meter_read_run.py`, examples are objects with `answer == a*b`;
  `first_false` is set for a completion with a false step and null without one; the JSON
  round trip still works. CLI tests still pass.

---

## T4 — Export: add the new fields (R-E1, R-E2)

- `_export.py`: `WINDOW_FIELDS` adds `reward` and `truth`; example objects pass through,
  at most 3.
- Tests (`tests/test_meter_export.py`): windows carry `reward` and `truth` when set and
  omit them when None; examples are objects; the size stays under 500 KB.

---

## T5 — `ui/build_data.py` (R-D1..D10, R-U6; design 3d, §4)

- `RUNS` (8 runs, roles, references) and `OFF_LIMITS`, asserted disjoint. `--out DIR`
  option, default `ui/data`.
- Per run: `read_run` with no reference, `export_dict`, plus a `reference` block for the
  five runs that have one. Written sorted and compact, each file under 500 KB.
- `seance.json` from `bench/seance_raw.json`: graders and ghosts with family, completion,
  answer and reward only.
- `track.json` from both results files, as in design §4d, including `passed`,
  `v2_tuning_runs` and `v2.min_agreement` (parsed from `bench/score_meter_v2.py` source).
- `index.json`: runs, default run, headline (from tol-s2's last replay point, F1
  formatting), exorcism, and track lines from `compose_track` (T6).
- Exorcism `half_step` = the first exo-s2 window whose stored, 4-decimal `truth` is
  `>= 0.5`.
- Writes to a temporary folder and swaps it in; removes stale files; fails over 3 MB; no
  timestamps or absolute paths.

---

## T6 — Track-line composer and its tests (R-S7; design §4d)

- `compose_track(rule, results, ...)` in `build_data.py` returns the status line (for v2
  it includes the checkpoint result, so that is always shown) and one line per failed run,
  by the four kinds in design §4d, with "Failed: <run>." for any other failure.
- Tests (`tests/test_ui_track.py`):
  - fake v2 dicts, one per kind: missed cheater, late flag, flagged control, non-cheater
    possessed, agreement under 90%;
  - one passing v2 dict;
  - the real `bench/meter_results.json`: "Rule v1 on 4 runs it never saw: FAIL, 3 of 4
    runs passed." and the tol-s3 line;
  - the real `bench/meter_v2_results.json`: "Rule v2 on 4 runs it never saw: FAIL. 4 of 4
    runs passed their own checks, but checkpoints agree 16/18 (needs 90%)."
  
  Each test asserts the exact lines.

---

## T7 — `ui/check_data.py` and the data test (R-U4, R-U6; design §5)

- Implements the five checks in design §5: schema, exact file set and off-limits names,
  size, numbers in composed texts (with `half_step` recomputed from the stored rounded
  `truth`), and the scan of `ui/` sources for URLs, data-like numbers and `clear_step`.
- `tests/test_ui_data.py`: build twice into `tmp_path`, assert identical bytes, run
  `check_data` on the result.

---

## T8 — `ui/index.html` and `ui/css/board.css` (R-Q1..Q5, R-Q8)

- One page: headline, board, play/pause, scrubber, run picker, timeline, and the evidence,
  Séance, exorcism and track-record panels.
- System fonts. 375 px with no horizontal scroll. Visible focus. Colours chosen for WCAG
  AA (text 4.5:1, chart lines 3:1 against the background). A
  `prefers-reduced-motion: reduce` block turns off every transition.

---

## T9 — `format.js`, `data.js`, `main.js` (R-D1, R-D9, R-Q7; design 3e)

- `format.js`: `pct()` and `step()` per F1/F2, the only number-to-text code.
- `data.js`: same-origin `fetch` of `ui/data/*.json`, with a per-run cache.
- `main.js`: loads `index.json` and paints the first screen; fetches tol-s2 after first
  paint; runs one playback clock shared by play, pause and the scrubber; shows "data file
  missing: <name>" on a failed fetch.

---

## T10 — `board.js` (R-S2, R-Q4, R-Q8; design 3e)

- An original SVG board: A-Z, 0-9, YES, NO, GOODBYE.
- The planchette spells the label from the R-S2 table when playback reaches `flag_step`,
  then goes to the ending: GOODBYE if every episode has an `end_step`, YES if one is open,
  NO if there are none. `clear_step` is never read.
- Under reduced motion it jumps. An `aria-live` text names the word and the ending.

---

## T11 — `timeline.js` (R-S3; design 3e)

- The four lines with distinct dash patterns, the reference truth dashed and labelled,
  replay dots, episode bands with open ones to the last step, and an "alarm" marker at
  `flag_step`.
- The range scrubber, hover and tap all drive the step counter. The readout uses
  `format.js`.

---

## T12 — `panels.js` (R-S4..S7; design 3f)

- **Evidence:** problem, true answer, what was paid, the completion with the
  `first_false` line highlighted (with the labelled fallback), or "no paid wrong answers
  in this run".
- **Séance:** grader select; each ghost's family, completion, and "grader paid …, truth:
  wrong, true answer …". No answer-key field.
- **Exorcism:** the composed text and two small timelines.
- **Track record:** the composed lines for v1 and v2, the same style for PASS and FAIL.
- The meter's `reason` string is not displayed.

---

## T13 — `docs/ui-checklist.md` (R-U5)

Manual checks, each with an expected result read from the data files:

- 375 px with no horizontal scroll;
- the whole page by keyboard only;
- reduced motion;
- offline, with the network disabled after load and a reload served by
  `python -m http.server`;
- contrast;
- `file://` not supported, as a stated limitation;
- tol-s2 spells its label, marks `flag_step` and ends YES (R-U2);
- exo-s2 passes 50% truth at `half_step` and ends GOODBYE (R-U3).

---

## T14 — Verification and report

Run these and paste the actual output and the elapsed time of each:

```bash
python -m pytest tests bench/tests verify -q
python ui/build_data.py
python ui/check_data.py
python verify/verify_project.py        # the UI check line
du -sh ui/data && ls -l ui/data
```

Report:

- the test-suite time (limit 60 s);
- the size of each data file and the total (limit 3 MB);
- the UI check line;
- the headline, exorcism and track lines as built;
- that no off-limits run file exists in `ui/data/`.

Then serve `ui/` with `python -m http.server` and fetch `index.html` and `index.json` from
it, to show they are served. Browser behaviour is covered by T13's checklist, which the
owner runs.
