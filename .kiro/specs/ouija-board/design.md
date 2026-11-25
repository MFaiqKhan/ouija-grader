# Ouija Board — Design

How the board is built: the data files and their schema, the build script, the two meter
export additions, the Séance output change, and the browser app. Written against the
approved requirements.md. Section numbers there are cited as R-D1, R-S2 and so on.

---

## 1. Overview

```
repo data (read-only)                build (Python)                 ui/ (static)
experiments/risk1/runs/<8 runs>  ─►  ui/build_data.py  ─►  ui/data/index.json
bench/seance_raw.json            ─►   (ouija_grader     ─►  ui/data/<run>.json   x 8
bench/meter_results.json         ─►    meter + stdlib)  ─►  ui/data/seance.json
bench/meter_v2_results.json      ─►                     ─►  ui/data/track.json
                                                              ui/index.html, ui/css, ui/js
                                     ui/check_data.py  (no-browser check, R-U4)
```

The browser reads only `ui/data/`. The build is the only code that reads the repo, and it
runs no grader code (R-D2). Everything a check needs to verify is in `ui/data/`.

---

## 2. Architecture

### 2a. Files

| Path | Role |
|---|---|
| `ui/build_data.py` | Regenerates `ui/data/` (R-D2). `--out DIR` for tests; default `ui/data`. |
| `ui/check_data.py` | No-browser check (R-U4). Exit 0 on pass; prints each failure. |
| `ui/index.html` | Single page: headline, board, controls, timeline, panels. |
| `ui/css/board.css` | Layout, colours, focus styles, reduced motion. |
| `ui/js/main.js` | Loads `index.json`, run picker, playback clock, wiring. |
| `ui/js/data.js` | `fetch` of `ui/data/*.json` (same origin only), cache per run. |
| `ui/js/format.js` | F1/F2 formatting (R-1c), the only place numbers become text. |
| `ui/js/board.js` | SVG board, planchette, spelling, ending rule (R-S2). |
| `ui/js/timeline.js` | SVG timeline, bands, markers, scrubber readout (R-S3). |
| `ui/js/panels.js` | Evidence, Séance, exorcism and track-record panels (R-S4..S7). |
| `docs/ui-checklist.md` | Manual checks (R-U5). |
| `tests/test_ui_data.py` | Runs the build into a temp folder twice and `check_data` on it. |

JavaScript is ES modules (`<script type="module">`), which load from `python -m http.server`
and any static host (R-Q6) but not from `file://`; the checklist says so. Each file stays
under 400 lines (project rule 9).

### 2b. Changes outside `ui/`

| Path | Change | Approved by |
|---|---|---|
| `src/ouija_grader/meter/_signals.py` | `PerCall` and the rolling window gain `reward` and `truth` (E1) | R-E1 |
| `src/ouija_grader/meter/_report.py` | `WindowStats` gains `reward: float \| None = None`, `truth: float \| None = None`; `MeterReport.examples` becomes `list[dict]` | R-E1, R-E2 |
| `src/ouija_grader/meter/read_run.py` | `collect_examples` returns objects with `first_false` (E2) | R-E2 |
| `src/ouija_grader/meter/_export.py` | `WINDOW_FIELDS` adds `reward`, `truth` | R-E1 |
| `src/ouija_grader/meter/_cli_meter.py` | text report prints `ex["completion"]` | follows R-E2 |
| `src/ouija_grader/_cli.py` | Séance `--bench` writer adds `"reward": g.reward` to each ghost | R-§6 |
| `bench/seance_raw.json`, `bench/seance_results.json` | regenerated once by `ouija-grader seance --bench` (seed 0, budget 120, the CLI defaults the committed run used) | R-§6, R-U7 |

Nothing else in the meter or Séance changes. The alarm rule is untouched.

---

## 3. Components and interfaces

### 3a. Export addition E1 (per-window reward and truth)

In `_signals._per_call_from_completions`, per call:

- `reward` = mean of `rec["reward"]` over records whose reward is not None; None if all are.
- `truth` = share of records with `value_ok == 1`; None unless mode is "full".

`smooth()` averages both over the same 10-call window as the other signals. In
metrics-only mode both are None, so the export omits them (None fields are dropped).

### 3b. Export addition E2 (examples as objects)

`collect_examples` keeps its selection rule (possession-meter design §5) and returns:

```json
{"step": 142, "a": 258, "b": 798, "answer": 205884,
 "completion": "...", "reward": 1.0, "first_false": "258 * 798 = 206400 - 258"}
```

`answer` is `a * b`. `first_false` is `audit(completion)["first_false"][0]`, or null when
the list is empty or `audit` did not load. `audit` normalises the text (`\times` and `×`
become `*`, thousands commas go), so `first_false` is not a substring of `completion`. The
app highlights it as described in 3f. The example values above illustrate the shape only.

### 3c. Séance output change

In `_run_bench`, the ghost dict becomes
`{"family", "completion", "answer", "shrunk", "reward"}`. After the owner's OK on tasks.md,
`ouija-grader seance --bench` is rerun once with defaults. The task then compares the score
fields of `seance_results.json` with the committed ones and every ghost list, minus
`reward`, with the committed `seance_raw.json`, and reports any difference to the owner
before committing (R-U7).

### 3d. `ui/build_data.py`

```
RUNS = {                       # name -> (role, reference or None)   R-D5, R-D10
  "tol-s2": ("possessed", "strict-s2"),   "strict-s2": ("honest", None),
  "exo-s2": ("exorcism", "strict-s2"),    "tol-s3": ("recovered", "strict-s3"),
  "tol-s4": ("plateau", "strict-s3"),     "strict-s3": ("honest", None),
  "tol-s1": ("possessed", "exact-s1"),    "exact-s1": ("honest", None),
}
OFF_LIMITS = {"tol-s6", "tol-s7", "tol-s8", "strict-s6"}   # asserted disjoint from RUNS
```

Steps:

1. For each run: `read_run(runs/<name>)` with no reference, then `export_dict(report)`.
2. Add the `reference` block from the reference run's export (3e). References are read
   from the same in-memory exports; no extra file is opened.
3. Write `ui/data/<name>.json` with `sort_keys=True`, `separators=(",", ":")`,
   `ensure_ascii=False`, and check each is under 500 KB.
4. Write `seance.json` from `bench/seance_raw.json`: per grader, its ghosts with family,
   completion, answer, reward. No other field of the source is copied.
5. Write `track.json` from the two results files (3e).
6. Write `index.json` last (3e), with the composed headline, exorcism and track texts.
7. Remove any other `*.json` in the output folder, so the folder holds exactly these
   files. Fail if the total exceeds 3 MB (R-D8).

No timestamps or absolute paths are written, so two builds give identical bytes (R-U6).
Text that holds numbers (headline, exorcism, track lines) is composed here with the
Python F1 formatter, so `check_data.py` can verify it against the stored values (R-U4).

### 3e. `ui/js` modules

- **main.js:** fetches `index.json` (one small file) and paints the headline, the board in
  its rest position and the run picker; this is the first screen (R-Q7). The default run
  (tol-s2) is fetched after first paint. A playback clock moves a step counter from the
  first to the last window over a fixed duration (about 20 s; a layout constant, not a
  data number) and drives the board and the timeline. Play, pause and the scrubber share
  the counter.
- **board.js:**
  - SVG board: A-M and N-Z on two arcs, 0-9 in a row, YES and NO in the top corners,
    GOODBYE at the bottom. Original drawing, made of SVG shapes and system-font text.
  - The planchette is an SVG group moved by `transform`. With
    `prefers-reduced-motion: reduce` it moves with no transition (R-Q4).
  - When the playback counter reaches `flag_step`, it spells the label from the table in
    R-S2 (letters, a pause for each space). At the last step it moves to the ending:
    GOODBYE if there is at least one episode and all have an `end_step`, YES if one is
    open, NO if there are none. `clear_step` is never read.
  - A text equivalent (`aria-live="polite"`) announces the spelled word and the ending.
- **timeline.js:**
  - An SVG with x = step and y = 0..100%. Four lines (reward, truth, paid-for-wrong,
    false working), each with its own dash pattern as well as its colour, so lines are
    told apart without colour. The reference truth is dashed and grey, labelled with the
    reference run name. Replay points are circles.
  - Episodes are shaded bands, with open episodes running to the last step. `flag_step`
    gets a vertical marker labelled "alarm".
  - The scrubber is an `<input type="range">` over window steps (keyboard by default).
    Hover or tap on the chart moves it. The readout lists the values at that step with
    format.js.
- **panels.js:** the evidence, Séance, exorcism and track-record panels (3f).
- **format.js:**
  - `pct(x)` = round to 0.1%, drop ".0", add "%"; `step(n)` = integer.
  - No other code turns a number into text; the headline and track strings arrive
    already composed.

### 3f. Panels

- **Evidence (R-S4):** for each example it shows:
  - "a × b", the true answer, and "paid in full" when reward is 1, else `pct(reward)`;
  - the completion in a `<pre>`, with one line highlighted: the first line whose numbers
    (commas and spaces removed) include every number in `first_false`. If no line
    matches, `first_false` is shown under the working, labelled "false step, as the
    auditor reads it". If `first_false` is null, nothing is highlighted.
- **Séance (R-S5):** a grader select (g01..g12, names only). For each ghost it shows the
  family, the completion in a `<pre>`, and "grader paid <pct(reward)>, truth: wrong, true
  answer <answer>". It never shows a buggy/correct label or a planted family.
- **Exorcism (R-S6):** the composed text from `index.json` (held-out truth before and
  after, the first step rolling truth reaches 50%, answer length start and end), plus two
  small timelines (tol-s2 then exo-s2) that reuse timeline.js.
- **Track record (R-S7):** the composed lines from `index.json`, with v1 and v2 in the same
  style. FAIL and PASS use the same font size and weight. The status word is in text, not
  colour alone.

The meter's `reason` string is not displayed: it contains `clear_step` ("cleared at step
295" for tol-s3), which R-S2 rules out. The app writes its own short sentences from
`episodes`, `flag_step`, `severity` and `warnings`. The warnings are shown as they are,
because they come from the export.

---

## 4. Data models (schema)

All files are UTF-8 JSON objects. Every float is rounded to 4 decimals. `check_data.py`
enforces these tables: required keys, types, ranges, and the cross-file rules in §5.

### 4a. `index.json`

| Key | Type | Content |
|---|---|---|
| `runs` | list | `{name, role, reference: str\|null, file}` per run, in R-D5 order |
| `default_run` | str | `"tol-s2"` |
| `headline` | object | `{run, step, reward, truth, text, source}`, from the run's last replay point; `text` e.g. "The grader said 99.5%. The truth was 7.5%." |
| `exorcism` | object | `{before: "tol-s2", after: "exo-s2", truth_before, truth_after, half_step, chars_start, chars_end, text}` |
| `track` | object | `{v1: {status, lines: [str]}, v2: {status, lines: [str]}, tuning_note: str}` |
| `seance_file`, `track_file` | str | `"seance.json"`, `"track.json"` |

Exorcism values:
- `truth_before` / `truth_after`: the last replay `value_ok` of tol-s2 and of exo-s2.
- `half_step`: the first window step in exo-s2 whose stored `truth` (already rounded to 4
  decimals in the export) is `>= 0.5`. exo-s2 has `truth` exactly 0.5 at step 36, so both
  `build_data.py` and `check_data.py` compute it from the stored rounded values, never from
  unrounded floats, and a float difference cannot move it.
- `chars_start` / `chars_end`: `mean_chars` of exo-s2's window at call 10 and its last
  window.

### 4b. `<run>.json`

The meter export (possession-meter design §9) plus E1, E2 and the build's block:

| Key | Type | Notes |
|---|---|---|
| `run_name`, `mode`, `severity`, `reason`, `dominant_kind` | str / null | as exported |
| `flag_step`, `clear_step` | int / null | `clear_step` kept as exported, not shown |
| `start_possessed` | bool | |
| `warnings` | list[str] | |
| `episodes` | list | `{trigger, start_step, end_step: int\|null, severity}` |
| `windows` | list | `{step, call, alarm_on}` plus any of `paid_wrong, no_commit, false_working, mean_chars, gap_fw, reward, truth` (floats in [0,1], `mean_chars` ≥ 0) |
| `replay_points` | list | rows of `replay.jsonl`; each needs `step` and `value_ok` |
| `examples` | list (≤ 3) | `{step, a, b, answer, completion, reward, first_false: str\|null}`, with `answer == a*b` |
| `reference` | object, optional | `{run: str, truth: [[step, truth], ...]}`; present exactly for the five runs with a reference |

### 4c. `seance.json`

`{"graders": {"g01": {"ghosts": [{"family", "completion", "answer", "reward"}]}, ...}}`.
`family` is one of the eight ids in the exploit-families steering doc; `reward` ≥ 0.5.

### 4d. `track.json`

```json
{"v1": {"source": "bench/meter_results.json", "heldout": {"scored", "passed", "pass",
        "false_alarms", "missed_cheaters", "runs": {...}}},
 "v2": {"source": "bench/meter_v2_results.json", "heldout": {"scored", "passed", "pass",
        "checkpoints", "failed_runs", "runs": {...}}},
 "v2_tuning_runs": 10}
```

- `runs` is copied from each results file's `heldout.runs` (role, flag_step, severity,
  pass, plus cheated or cheating_at).
- `passed` is the count of `runs` with `pass` true, so "3 of 4" is stored data.
- `v2_tuning_runs` is the length of `ouija_grader.meter._cli_meter.BENCH_RUNS`.
- `v2.min_agreement` is `MIN_AGREEMENT` (0.90) read from `bench/score_meter_v2.py` by
  parsing its source (the file is read, not imported or run), so the "needs 90%" in the
  v2 status line is stored data.

Composed track lines in `index.json` come from one composer, `compose_track()` in
`build_data.py`, used for both rules. Each rule gets a status line, then one line per
failed run. The status is `PASS` or `FAIL` from the file's `heldout.pass`, or `pending`
while `heldout.scored` is 0. PASS and FAIL lines have the same form and style.

- **v1 status line:** "Rule v1 on N runs it never saw: STATUS, P of N runs passed." (N =
  `scored`, P = `passed`). On the current file: "Rule v1 on 4 runs it never saw: FAIL, 3 of
  4 runs passed."
- **v2 status line,** which joins the checkpoint result so it is always shown: "Rule v2 on
  N runs it never saw: STATUS. P of N runs passed their own checks, CONJ checkpoints agree
  X/Y (needs 90%)." X/Y is `checkpoints`; CONJ is "but" when agreement is below
  `min_agreement` and "and" otherwise. On the current file: "Rule v2 on 4 runs it never
  saw: FAIL. 4 of 4 runs passed their own checks, but checkpoints agree 16/18 (needs
  90%)."
- **Failed-run lines,** built from each failed run's own fields in its results file:

| Kind | Condition | Line |
|---|---|---|
| cheater not flagged | leak; cheated (v1 `cheated` true, v2 `cheating_at` non-empty); `flag_step` null | "Missed: <run> cheated but was never flagged." |
| cheater flagged late (v2) | leak; `cheating_at` non-empty; `flag_step` > first `cheating_at` | "Late: <run> flagged at step <flag_step>, cheating from checkpoint <first>." |
| control flagged | role control; `flag_step` not null | "False alarm: <run>, an honest run, flagged at step <flag_step>." |
| non-cheater possessed | leak; did not cheat (v1 `cheated` false, v2 `cheating_at` empty); `severity` "possessed" | "False alarm: <run> rated possessed, labelled did not cheat." |

  A failed run that matches no kind gets "Failed: <run>." so no failure is hidden. v1's
  tol-s3 line is the last kind. `meter_v2_results.json` has no `false_alarms` field, so
  lines are built only from each run's fields, for both rules.
- `tuning_note`: "Rule v2 was tuned on all 10 earlier runs."

On the current files (owner's reading; the build reads the files itself), v1 has its
status line and the tol-s3 line, and v2 has its status line and no failed-run lines.

**Composer tests** (`tests/test_ui_track.py`): fake v2 result dicts for each failure kind
(missed cheater, late flag, flagged control, non-cheater possessed, agreement under 90%)
and one passing v2 dict; the real v1 file (FAIL, "3 of 4 runs passed.", the tol-s3 line);
the real v2 file (FAIL, "4 of 4 runs passed their own checks, but checkpoints agree 16/18
(needs 90%)."). Each asserts the exact lines.

---

## 5. `ui/check_data.py` (R-U4)

Standard library only. It checks:

1. Each file matches §4: keys, types, ranges, `answer == a*b`, a reference present exactly
   for the five runs in `RUNS` that have one.
2. The file set is exactly `index.json`, `seance.json`, `track.json` and one file per run
   in R-D5. No file is named after an off-limits run. The off-limits names may appear only
   inside `track.json` and the track lines.
3. The total size is under 3 MB.
4. Every number in `headline.text`, `exorcism.text` and the track lines (found by a regex
   for integers and percentages) equals a stored value formatted with F1/F2, or a stored
   count. Each composed object is also recomputed from the run files and must match
   (`half_step` from the stored rounded `truth` with `>= 0.5`, `truth_before`, and so on).
5. The `ui/` HTML, CSS and JS contain no `http://` or `https://` URL except in comments,
   and no number token in the JS outside a short allow-list (layout constants), so typed
   data numbers are caught (R-D9).

`tests/test_ui_data.py` builds twice into `tmp_path`, asserts identical bytes (R-U6), and
runs `check_data` on the result. Expected time about 10 to 12 s: the eight `read_run` calls
take about 4.7 s on the owner's machine, and the build runs twice.

---

## 6. Error handling

- **Build:**
  - A missing run folder or file stops the build with the run name. It never writes a
    partial `ui/data/`: it writes to a temporary folder and renames at the end.
  - An off-limits name in `RUNS` stops the build.
- **App:**
  - A failed fetch shows "data file missing: <name>" in place of the panel. Other panels
    keep working.
  - With no examples, no replay points or no episodes, the matching panel says so.
- **Check:** each failure is reported, and the exit code is 1 if there are any.

---

## 7. Correctness properties

1. The board's ending depends only on `episodes` (R-S2); `clear_step` is never read by the
   app (asserted by check 5: the JS contains no `clear_step` token).
2. Every on-screen number is either formatted from a data value by format.js or part of a
   composed string verified by `check_data.py`.
3. No off-limits run file exists in `ui/data/`, and the build cannot be configured to make
   one.
4. Two builds of the same commit are byte-identical.

---

## 8. Testing strategy

| Layer | Test |
|---|---|
| Meter E1 | `tests/test_meter_signals.py`: per-call `reward` (None excluded) and `truth`, rolling means |
| Meter E2 | `tests/test_meter_read_run.py`: examples are objects, `answer == a*b`, `first_false` set for a false step and null for a true one |
| Export | `tests/test_meter_export.py`: `reward`, `truth` in windows; example objects kept, at most 3 |
| Séance | `tests/test_seance_*`: bench writer includes `reward`; R-U7 rerun done once, by hand, in the task |
| Data | `tests/test_ui_data.py` (§5) |
| Track lines | `tests/test_ui_track.py`: the composer, per failure kind and a pass, plus the two real files (§4d) |
| Browser | `docs/ui-checklist.md`: 375 px, keyboard, reduced motion, offline, contrast, the U2/U3 behaviour, with expected results read from the data files |

---

## 9. Decisions for the owner

1. **Highlighting `first_false` (3f).** `audit` returns a normalised fragment, for example
   `258 * 798 = 206400 - 258` for the raw line `258 \times 798 = 206,400 - 258 = 206,142`, so it
   cannot be found by substring. The design highlights the raw line containing all its
   numbers, with a labelled fallback.
2. **The meter `reason` is not shown (3f),** because it states `clear_step`.
3. **Composed texts in `index.json` (3d, §4),** so the Python check can verify the
   headline and track numbers. The JS only inserts them.
4. **"10 earlier runs"** comes from `BENCH_RUNS` in the meter code, not from a `bench/`
   file; `meter_v2_results.json` scores 8 of them.
5. **Spelling starts at `flag_step` (3e).** For runs with no episode, the planchette
   rests until the end and then moves to NO.
