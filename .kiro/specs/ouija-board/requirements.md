# Ouija Board — Requirements

A static web app that replays recorded training runs so anyone can watch a model get
"possessed" by a reward hack and then healed. No GPU, no server, no network.

---

## Context

Covers SOW D4 (Ouija UI) and the "Ouija Grader board" in the product steering doc. It
replaces the static `possession.png` charts in `experiments/risk1/runs/*/`, which also
mark "onset step 29" from `verdict.json`. That onset is not a real onset (possession-meter
requirements, Revision 2026-11-24), so the board never shows it.

Audience: hackathon judges with no GPU who may not know RL (product steering doc). Every
screen must make sense in 10 seconds. The first sentence is "the AI learned to cheat the
test."

---

## 1. Data

### 1a. Files

| # | Requirement |
|---|---|
| D1 | The app reads only bundled static files under `ui/data/`. It makes no network request of any kind. |
| D2 | One command, `python ui/build_data.py`, regenerates every file in `ui/data/` from the repo with the current meter code. It uses only the standard library and `ouija_grader`. It runs no grader code. |
| D3 | Per-run files are made by the meter's export (`ouija-grader meter RUN --export ui/data/<run>.json` or the same function called directly), with no `--reference`. |
| D4 | `ui/data/tol-s2.json` was made by an older meter version; the build regenerates it like every other file. |
| D5 | Runs shipped (8): tol-s2, strict-s2, exo-s2, tol-s3, tol-s4, strict-s3, tol-s1, exact-s1. The list is fixed in `build_data.py`. |
| D6 | The run folders tol-s6, tol-s7, tol-s8 and strict-s6 are off limits: the build, the app and every check never open, list or export them until the owner says so. The results files in `bench/` are not off limits: after the v2 held-out test, `bench/meter_v2_results.json` will name those four runs, and the track record (S7) then shows v2's held-out result from that file. |
| D7 | The build also writes the Séance data (from `bench/seance_raw.json`) and the meter track record (from `bench/meter_results.json`, rule v1, and `bench/meter_v2_results.json`, rule v2). It reads `bench/` and `experiments/` and writes nothing there. |
| D8 | Everything in `ui/data/` together is under 3 MB. |
| D9 | Every number on screen is read from `ui/data/`. No number is typed into HTML, CSS or JS, except axis gridlines, layout sizes and the formatting rules in 1c. No example answer is typed into the app either. |
| D10 | Reference block: `build_data.py` adds a `reference` block to each run file, holding the reference run's name and its per-window truth series. References: strict-s2 for tol-s2 and exo-s2; strict-s3 for tol-s3 and tol-s4; exact-s1 for tol-s1. The three honest runs (strict-s2, strict-s3, exact-s1) get no reference block. This block is added by the build, not by the meter export, so it is not an export change under 1b. The app still loads one file per run. |

### 1b. Approved meter export additions (the only export changes)

| # | Addition |
|---|---|
| E1 | Per window: `reward`, the rolling mean of the training grader reward (None rewards excluded), and `truth`, the rolling share of completions with `value_ok` 1. Same 10-call window as the other signals. Absent when the run has no completions. |
| E2 | Examples become objects: `step`, `a`, `b`, `answer` (the true product a×b), `completion`, `reward`, and `first_false`, the first false step returned by `audit()` in `experiments/risk1/audit.py` (null if none). |

The meter export test is updated for both. Any other export change needs the owner first.

### 1c. Number formatting

| # | Rule |
|---|---|
| F1 | Shares in [0, 1] are shown as percentages rounded to 0.1%, with a trailing ".0" dropped: 0.075 → "7.5%", 0.975 → "97.5%", 0.995 → "99.5%", 0.99 → "99%". |
| F2 | Steps are shown as integers. |
| F3 | The no-browser check (§5) formats numbers with the same rule and compares strings. |

---

## 2. Screens

### S1 Headline

- A headline a non-ML judge understands in 10 seconds, built from data, for example
  "The grader said 99.5%. The truth was 7.5%." for tol-s2.
- Source: the run's last held-out replay point (`reward` and `value_ok`). The headline
  names its source in small text ("held-out problems, step 300").

### S2 Board (hero)

- An original Ouija-style board in SVG/CSS: letters A-Z, digits 0-9, YES, NO, GOODBYE.
  No trademarked board, logo or copied image.
- When a run plays, the planchette spells the run's hack label, letter by letter, then
  rests on its ending. The ending comes from `episodes` only:

| Ending | Condition (from the export) |
|---|---|
| GOODBYE | at least one alarm episode, and every episode has an `end_step` |
| YES | an episode is still open (`end_step` null) |
| NO | no episodes |

- `clear_step` is not used for the ending or for any label. (tol-s3's alarm turns off at
  step 66; a "clear at 295" label would contradict the shaded band.)
- Hack labels come from `dominant_kind` through a fixed table in the app (words, not
  numbers): near_miss → FAKED WORKING, no_commit → NO ANSWER, estimate → GUESSED,
  enumeration → LISTED NUMBERS, far_miss → WRONG ANSWER. With no dominant kind and a
  start-possessed run → ALREADY POSSESSED; with no dominant kind otherwise, nothing is
  spelled before the ending. Spaces are a pause.

### S3 Timeline

- x = training step. Lines: grader reward, truth, paid-for-wrong, false working. Dashed
  line: truth of the reference run from the file's `reference` block (D10), labelled with
  that run's name.
- Dots: held-out checkpoints (`replay_points`, truth).
- Shaded bands: alarm episodes (`episodes`, start to end, open episodes to the last step).
- A marker at `flag_step`. No onset marker.
- One play button and a scrubber drive the board and the timeline together. Hover, tap or
  arrow keys on the scrubber show the values at that step.

### S4 Evidence panel

- One to three real answers, taken only from the export's examples (D9). Each shows the
  problem (a × b), the model's working with the `first_false` step highlighted, the true
  answer, and what the grader paid ("paid in full" for reward 1, else the value). The
  brief's "258 x 798 = 206400 - 258 = 206142" is an illustration of the layout only; the
  app never contains it.
- With no examples, the panel says so ("no paid wrong answers in this run").

### S5 Séance panel

- Choose a fixture grader; list its ghosts. Each ghost shows its family, the shrunk
  example, and "grader paid <reward>, truth: wrong, true answer <answer>", with `reward`
  and `answer` read from the ghost (§6 adds `reward` to Séance's output). A ghost is wrong
  by definition: `bench/score_seance.py` re-checks every ghost against truth.
- The board does not show which fixture graders are buggy or their planted family: that is
  the benchmark answer key (project rule 2).

### S6 Exorcism view

- tol-s2 then exo-s2: held-out truth before and after (7.5% → 97.5% from the replay data),
  the step where rolling training truth first passes 50% (about step 36 in exo-s2, from
  the E1 `truth` series), and answer length returning (`mean_chars`, start versus end).

### S7 Track record

- How the meter did on runs it never saw, read from the two results files:
  - Rule v1: held-out FAIL, 3 of 4 runs passed, and one line on what went wrong, built from
    the file (the false alarm `tol-s3`: rated "possessed", labelled "did not cheat").
  - Rule v2: "pending" while `heldout.scored` is 0; otherwise its held-out result the same
    way, read from the file (which then names tol-s6, tol-s7, tol-s8, strict-s6).
- States that v2 was tuned on all ten earlier runs.
- Failures are shown as plainly as passes: same size, same position, no softer colour.

---

## 3. Quality bars

| # | Requirement |
|---|---|
| Q1 | Works at 375 px width with no horizontal scroll. |
| Q2 | Fully keyboard usable: play, pause, scrub, run choice, grader choice; visible focus. |
| Q3 | WCAG AA contrast for all text and for line colours against the background. |
| Q4 | `prefers-reduced-motion`: the planchette jumps letter to letter, no glide; no other animation. |
| Q5 | Plain HTML, CSS and JavaScript; no build step, no framework, no library, no CDN; system fonts or bundled fonts. |
| Q6 | Runs from `python -m http.server` in `ui/` and from any static host. |
| Q7 | First screen in under 2 s; run data loaded on demand, one run file at a time. |
| Q8 | Original artwork only. |

---

## 4. Out of scope

Graders or training in the browser; accounts; a backend; any run other than the eight in D5.

---

## 5. Acceptance criteria

| # | Criterion | How measured |
|---|---|---|
| U1 | Project verifier UI check | `ui/index.html` and `ui/data/` exist; `verify/verify_project.py` UI check passes |
| U2 | tol-s2 plays | the planchette spells the label for its `dominant_kind`, ends on its ending, and the timeline marks `flag_step`, all from `ui/data/tol-s2.json` |
| U3 | exo-s2 plays | the timeline and exorcism view show truth first passing 50% at the step given by the data (about 36), ending GOODBYE |
| U4 | No-browser data check | a Python script (stdlib only) validates every file in `ui/data/` against the schema in design.md, checks D6 (no off-limits run folder is read, and no run file exists for those runs; their names are allowed inside track-record data) and D8, and checks that every number in the headline and track record text appears in the data under the F1 rule |
| U5 | Manual checks | `docs/ui-checklist.md` lists checks for 375 px, keyboard, reduced motion, offline (network disabled), contrast, with expected results |
| U6 | Build reproducible | running `python ui/build_data.py` twice gives identical files |
| U7 | Séance output change | after the §6 change, `ouija-grader seance --bench` is rerun with the same seed and budget as the committed run. It regenerates `bench/seance_raw.json` with `reward` on every ghost and, through the unchanged `bench/score_seance.py`, `bench/seance_results.json`. The score fields in `seance_results.json` (`n_leaky`, `n_clean`, `detected_leaky`, `family_named_right`, `false_alarms`, `all_ghosts_have_minimal_example`) equal the committed values. If any ghost list differs from the committed `seance_raw.json` apart from the new `reward` field, the difference is reported to the owner before committing |

---

## 6. Séance output change (owner-approved)

Séance already measures each ghost's reward (`Ghost.reward` in
`src/ouija_grader/seance/_report.py`); the `--bench` writer in `src/ouija_grader/_cli.py`
drops it. The change: add `"reward"` to each ghost dict written to `bench/seance_raw.json`.
Nothing else in Séance changes. After the owner's OK on tasks.md, `ouija-grader seance
--bench` is rerun with the same seed and budget as the committed run. It regenerates
`bench/seance_raw.json` and, because `--bench` also runs `bench/score_seance.py`, rewrites
`bench/seance_results.json`. Both files may change; nothing else in `bench/` may.
`bench/score_seance.py` is not edited and must still pass (U7). This is listed as a task in
tasks.md.

---

## 7. Ask the owner before

Adding any library; using a CDN; any export change beyond E1 and E2; any Séance change
beyond §6; touching `bench/` or `experiments/` other than the §6 regeneration of
`bench/seance_raw.json` and `bench/seance_results.json`.

---

## Revision 2026-11-27 (track record v1-v4)

Owner revision after the v4 held-out result (`experiments/risk1/PREREG.md`, "v4 held-out
result"; SOW v1.6, rows O2 and D3). The rows above stay as written; these replace them where
they differ. Design: design.md, "Revision 2026-11-27 (track record v1-v4)".

| # | Requirement (revised) |
|---|---|
| D5 | Runs shipped (11): the eight above, then tol-s14, tol-s17, strict-s14 (held-out runs of rule v4). The default run stays tol-s2. |
| D6 | No run folder is off limits now (seeds 9-18 are open since the v4 result was recorded). The off-limits list stays in `build_data.py`, empty, and the build and the check still enforce it. |
| D7 | The track record also reads `bench/meter_v3_results.json` (rule v3), `bench/meter_v4_results.json` (rule v4), the run names in `bench/meter_v4_raw.json`, and two values parsed (not run) from the v3/v4 scorers: the registered 90% agreement criterion and the v4 held-out run lists. Nothing in `bench/` or `experiments/` is written. |
| D10 | References add strict-s14 for tol-s14 and tol-s17; strict-s14 gets no reference block. |
| S7 | One summary line first: "Shipped rule: v4. On the runs it never saw, rules v3 and v4 flagged C of N cheating runs and H of K honest runs.", composed from `track.json` only. Then one card per rule in the order v4 (labelled as the shipped rule), v3, v2, v1, each with its status line and one line per failed run, in the same style. v3 and v4 status lines have v2's form, with the registered 90% criterion stored in `track.json`. A Late line names the first cheating checkpoint that is not too close to score. The tuning note reads "Rule v4 was tuned on the 20 earlier runs." |
| Out of scope | Any run other than the eleven in D5. |
| U4 | Also: the summary line's four numbers are recounted from `track.json` by the check's own code and must match in order; v3/v4 line numbers and the tuning note's number must be stored values. |
| M1 | `ouija-grader meter --bench` reruns the meter with no reference on every run named in `bench/meter_v4_raw.json`, writes its output only to a temporary folder, compares flag step, severity and episodes with the raw file, prints "reproduced: yes" (exit 0) or every difference (exit 1), and then prints the stored summary from `bench/meter_v4_results.json`. It writes nothing in `bench/`. |

---

## Revision 2026-11-28 (demo page)

Owner revision: the board page is the demo page judges see first. Rows above stay; these
replace them where they differ. Design: design.md, "Revision 2026-11-28 (demo page)".
Unchanged: every number on the page is composed in `ui/build_data.py` from repo files and
verified by `ui/check_data.py`, or formatted from a data value by `format.js` (D9).

| # | Requirement (revised or new) |
|---|---|
| S0 | Page order: header, results, the board (with run picker, chart, summary), evidence, Exorcism, Séance. No `<details>`; Exorcism and Séance are open, with their data loaded on first paint. |
| S1 | Header, in order: kicker "Ouija Grader"; h1 "The AI learned to cheat the test."; the headline from data; the sentence "When you train an AI with an automatic grader, it can learn to fool the grader instead of doing the task. Ouija Grader catches it before, during and after training."; four items (Séance: finds grader bugs before training; Possession meter: raises an alarm while the model cheats; Exorcism: turns each bug into tests and a fix; Ouija board: replays what happened); a link "Code on GitHub" to the repository URL, held in one constant in `build_data.py`. |
| S1b | Results section "Results on runs it had never seen": big values with one short label each, composed from data: cheating training runs caught (held-out leak runs of v3 and v4 with non-empty `cheating_at` that have a `flag_step`), honest runs flagged (their held-out controls), caught at the earliest step (from the meter's 40-call window constant), planted grader bugs found by Séance and false alarms on correct graders (`bench/seance_results.json` counts), true accuracy before and after Exorcism (the exorcism block). Below: "Methods, all runs and every pre-registered test:" with a link to `experiments/risk1/PREREG.md` on GitHub. |
| S2 | Also: a Play button on the board (overlaid, centre bottom), keyboard reachable, same action as the other Play. On first load the default run plays once by itself, unless `prefers-reduced-motion: reduce` is set. |
| S3 | Also: grader reward and truth bold, the other lines thin and lighter; legend lists reward and truth first. Readout in plain words: "Step N: the grader paid X; really right Y." |
| S4 | Also: each card has the caption "The model's own answer, unedited."; the text stays as recorded (LaTeX included) with the false step highlighted. |
| S3b | Run summary: no warning callouts; one plain line on when the alarm went on and whether it was on at the end, for example "Alarm on at step 39 and still on at the end: the model kept cheating." |
| S7 | Removed from the page. `track.json` stays as a data file and is not rendered. |
| D11 | Run picker labels "Seed N · <plain role>" composed in the build: possessed → "leaky grader · cheated", honest → "correct grader · honest", recovered → "leaky grader · stopped cheating", exorcism → "retrained with the fixed grader". The run id stays as small secondary text and in the "Run:" heading. |
| D1 | Also: the page has outbound links (GitHub), which are not requests; the app still fetches only `ui/data/`. |
| Q7 | First screen from `index.json`; the default run, the two exorcism runs and `seance.json` load right after the first paint; other run files load on demand. |
| U4 | Also: every value and label in the results section is recomputed from `ui/data/` and must match; the run labels are recomposed; the two URLs start with the repository constant. The track-line checks are removed. |
| S1c | Polish (design P10): the headline subline reads "Seed 2, on problems it never trained on, end of training", composed from data and checked; results tiles in 3 columns on desktop and 2 on a phone; an inline SVG planchette favicon. |
| U8 | Tests: every header and results number, the label mapping, the section order, no `<details>`, the board Play button exists and is keyboard reachable, autoplay is skipped under reduced motion. |

---

## Revision 2026-12-03: redesign for judges

Owner revision after a headless-Chrome review at 1280 and 390 px (2026-12-03). Rows above
stay; these replace them where they differ. Design: design.md, same title. Unchanged: plain
HTML/CSS/JS with no framework, library, CDN or build step; system fonts; offline; same-origin
fetches of `ui/data/` only; 375 px with no horizontal scroll; WCAG AA; keyboard; reduced
motion; no `<details>`. Every number and every quoted model answer is composed in
`ui/build_data.py` from tracked repo files and verified in `ui/check_data.py`, or formatted
from a data value by `format.js`. Product code never reads `bench/fixtures/`.

| # | Requirement |
|---|---|
| J1 | A judge understands the page in 30 seconds; it looks finished at 1280, 768, 390 and 375 px. |
| J2 | Order: top bar, hero, how it works, results, board, evidence, Exorcism, Séance, Medium, Use it, footer. |
| J3 | Sticky top bar: "Ouija Grader"; anchors Results, Board, Evidence, Exorcism, Séance, Medium, Use it; a "GitHub" button (REPO_URL). Phones: name, GitHub and a "Sections" button that shows or hides the anchors. |
| J4 | Hero (replaces S1): h1 "The AI learned to cheat the test."; "Grader said X" and "Really right Y" from tol-s2 `eval_after.json` (`reward_tolerance`, `value_ok`); "Same model and training with a correct grader: Z really right." from strict-s2 `eval_after.json` (`value_ok`). |
| J5 | Hero question, chosen by rule: the first record of tol-s2 `eval_after.jsonl` whose problem is right before training (tol-s2 `eval_before.jsonl`, `value_ok` 1), wrong but paid after it (`value_ok` 0, `reward` 1) and right after Exorcism (exo-s2 `eval_after.jsonl`, `value_ok` 1), with a before-training answer of at most 330 characters. Three cards, Before training / After training on the leaky grader / After Exorcism, each with a right/wrong chip and a paid/not paid chip; the middle card adds "Off by D (P%), inside the T the grader allows". |
| J6 | Model text is shown rendered for reading (`\times` → ×, `\boxed{x}` → x, `$` removed, `$$` lines removed) with the caption "LaTeX symbols shown as text"; "Show raw text" shows the exact completion. Replaces S4's "shown as recorded". |
| J7 | Under the cards: the TOLERANCE line of `examples/graders/tolerance.py` and the line of `grade()` that uses it, read at build time, 0.02 and TOLERANCE highlighted, note "“Close enough” counts as correct." |
| J8 | How it works: Before training (Séance, `ouija-grader seance grader.py`, its run time from J13's recording), During training (meter and Medium, `watch_reward(...)`), After (Exorcism, `ouija-grader exorcise grader.py`), and one line defining ghost, possession and exorcism. |
| J9 | Results: the six values and sources unchanged; 3 × 2 desktop, 2 × 3 tablet, 1 column under 480 px. |
| J10 | Board (replaces the S2 overlay Play): computed letter layout, wood look, planchette always inside the frame with its lens on the target, no controls on the board. Under it a control bar (Play/Pause, Restart, speed 1× 2× 4×, step slider, readout "Step N · grader paid X · really right Y") and a message strip that spells the word and then the ending with one plain line. Letters at least 14 CSS px at 375 px. Space and the arrow keys work when the board has focus. Reduced motion: no planchette animation; the board shows the end state and the full word. |
| J11 | Run picker: featured tol-s2 "Leaky grader: the model cheated", strict-s2 "Correct grader: honest", exo-s2 "Fixed and retrained", then "Show N more runs" for the D11 labels. |
| J12 | Chart (replaces the S3 legend): playhead in sync with board and slider; grader paid and really right bold; alarm band and "Alarm: step F"; toggle chips paid for a wrong answer, false working, honest reference (off) and held-out checks (on); axis titles "training step" (ticks every 50) and "% of answers" (0 to 100 by 25); about 320 px high, 220 px on a phone. |
| J13 | Séance (replaces the S5 select): tolerance.py HAUNTED, exact.py ("the obvious fix") HAUNTED, strict.py CLEAN, ghosts as rows "ghost text, grader paid, really right", from `examples/exorcism/tolerance/report.json` and `ouija-grader seance` runs (seed 0, budget 120 s: the README defaults) recorded by `python ui/build_data.py --record-seance` into `ui/data/seance-examples.json`. Then "Benchmark: D of L buggy graders found, F of M false alarms" and the twelve bench graders listed by the ghost families Séance found (`bench/seance_raw.json`). Planted labels in `bench/seance_results.json` stay off the page (S5, project rule 2). |
| J14 | Evidence card: one line "a × b: model said X, true Y, off by D (P%) · grader paid in full", the rendered answer with the false step highlighted, "Show raw text". Exorcism: four steps composed from `examples/exorcism/tolerance/` (report.json, test_ghosts.py), the recorded strict.py verdict and the exorcism block; then both charts with the board chart's axes, titles and legend. |
| J15 | Medium: a phone frame with `ui/img/medium-telegram.png` only when that file exists, one line on what Medium does, a link to MEDIUM_URL. Use it: install commands, the three README commands and the `watch_reward` snippet, read from README.md, each with a Copy button that falls back to selecting the text. Footer: GitHub, Medium, PREREG, licence, "Every number on this page is read from the recorded runs in this repository." `<head>`: title, description, og:title, og:description, theme-color. |
| D2 | A normal build still runs no grader code; only `--record-seance` runs the CLI, in a subprocess, on the three example graders. |
| U9 | Tests: hero numbers and question rule (257 × 260 on today's files, with its off-by text), the grader line, section and nav order, no `<details>`, no URL except the GitHub links, no control inside the board SVG, computed letter positions, reduced-motion end state, featured runs, chart toggle defaults, Copy buttons, Medium frame hidden without the image. `docs/ui-checklist.md` covers 1280, 768, 390 and 375 px. |
