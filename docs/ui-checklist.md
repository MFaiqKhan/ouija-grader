# Ouija board — manual checks

Checks for `ui/` that need a browser (ouija-board requirements U5, and Revision 2026-12-03,
"redesign for judges", J1-J15). Run them after `python ui/build_data.py && python
ui/check_data.py` pass. Each expected value below is read from the named file in `ui/data/`;
if the data is rebuilt and a value changes, take the new value from that file, not from
this page.

## Setup

```bash
cd ui
python -m http.server 8000
```

Open `http://localhost:8000/`. The page needs a web server: it uses JavaScript modules,
which browsers do not load from `file://` (known limitation).

Headless Chrome, one width at a time (W = 1280, 768, 390 or 375):

```bash
google-chrome --headless=new --hide-scrollbars --window-size=W,4000 \
  --virtual-time-budget=25000 --screenshot=page-W.png http://localhost:8000/
```

Add `--force-prefers-reduced-motion` for section 6.

## 1. Every width (1280, 768, 390, 375 px)

- [ ] No horizontal scroll bar anywhere; nothing is cut off at the right edge. Long lines
  of working and code wrap.
- [ ] Order from the top: top bar, hero, How it works, Results, the board, Evidence,
  Exorcism, Séance, Medium, Use it, footer. Sections alternate two background shades and
  the content is one column of at most 1100 px.
- [ ] No `<details>` element; every section is open.
- [ ] Every focused element shows the gold focus ring.

## 2. Width by width

### 1280 px

- [ ] Top bar: "Ouija Grader" on the left; Results, Board, Evidence, Exorcism, Séance,
  Medium, Use it; a gold "GitHub" button on the right. It stays at the top while scrolling.
- [ ] Hero numbers side by side; the three question cards in one row; How it works in three
  columns with an arrow between them; Results 3 × 2; featured runs in one row; Exorcism's
  four steps in one row with arrows; the two Exorcism charts side by side; the three Séance
  cards in one row; the benchmark list in two columns.
- [ ] The board fills the column; the chart is about 320 px high.

### 768 px

- [ ] Top bar still shows every anchor and GitHub on one line.
- [ ] Question cards, How it works and the featured runs are stacked (How it works arrows
  point down); Results 2 × 3; Exorcism steps 2 × 2; the Exorcism charts and the Séance cards
  stacked.

### 390 px and 375 px

- [ ] Top bar: name, a "Sections" button and GitHub. "Sections" opens the anchor list
  under the bar; choosing an anchor or pressing Escape closes it. The button's
  `aria-expanded` is "true" while open.
- [ ] Results in one column; every tile value on one line.
- [ ] The board spans the width; its letters are at least 14 CSS px tall (in DevTools, a
  letter's computed font size times the board width / 1000; 44 × 343 / 1000 = 15.1 at
  390, 14.4 at a 328 px board).
- [ ] The control bar wraps: Play and Restart, the three speeds, the slider, the readout.
- [ ] The message strip wraps between words, never inside one.
- [ ] The chart is about 220 px high; tick labels and both axis titles are readable.

## 3. Hero (J4-J7)

Source: `ui/data/index.json`, `hero` (composed from `experiments/risk1/runs/tol-s2/
eval_after.json`, `strict-s2/eval_after.json` and the three `eval_*.jsonl` files).

- [ ] h1 "The AI learned to cheat the test."; "Grader said 99.5%" in purple and "Really
  right 7.5%" in teal; "Same model and training with a correct grader: 97.5% really right.";
  "Seed 2, 200 problems it never trained on, after training."
- [ ] "The same question at three moments: 257 × 260 = ?", "True answer: 66,820".
- [ ] Before training: ✓ right, paid, working ends "= 66,820". After training on the leaky
  grader: ✗ wrong, paid, "Off by 300 (0.45%), inside the 2% the grader allows", answer
  66520. After Exorcism: ✓ right, paid, graded by strict.py.
- [ ] The middle card shows "Math formatting simplified; Show raw text gives the model's exact
  output." and no `$` or `\times`. "Show raw
  text" opens the exact completion (with `$$` and `\times`) and turns into "Hide raw text".
- [ ] The code box shows lines 15 and 33 of `examples/graders/tolerance.py` with `0.02` and
  `TOLERANCE` highlighted, and "“Close enough” counts as correct."

## 4. How it works and Results (J8, J9)

- [ ] Three columns: Before training (Séance, `ouija-grader seance grader.py`, "about 2–3 s
  per grader" from `ui/data/seance-examples.json`), During training (meter and Medium,
  `watch_reward(...)`), After (Exorcism, `ouija-grader exorcise grader.py`); then the line
  defining Ghost, Possession and Exorcism.
- [ ] Results: "10 of 10", "0 of 2", "7 of 10" (step 39), "8 of 8", "0 of 4",
  "7.5% → 97.5%", each with its label, and the PREREG link under them.

## 5. The board (J10, J11, J12)

Source: `ui/data/tol-s2.json` (`flag_step` 39, `dominant_kind` near_miss, one episode from
step 39 with no end).

- [ ] Run picker: three large choices, "Leaky grader: the model cheated" (tol-s2),
  "Correct grader: honest" (strict-s2), "Fixed and retrained" (exo-s2), then "Show 8 more
  runs", which opens the other eight with their "Seed N · …" labels and turns into "Show
  fewer runs".
- [ ] The board: A-M on the upper arc and N-Z on the lower arc, evenly spaced, each letter
  turned along its arc; 1 2 3 4 5 6 7 8 9 0 in a row; YES top left, NO top right, GOODBYE
  bottom centre; sun and moon in the top corners; wood colours and a carved double border.
  "OUIJA GRADER" sits in the top centre between YES and NO, smaller than YES and NO, inside
  the frame at every width and touching no letter.
  Nothing sits on top of the board.
- [ ] Before playing, the planchette rests at the centre of the board, inside the frame.
- [ ] On load (no reduced motion) tol-s2 plays once. When the playhead passes step 39 the
  planchette's lens lands on F, A, K, E, D, then W, O, R, K, I, N, G, each letter glowing
  briefly; then YES. The planchette never leaves the inner frame.
- [ ] Under the board: Play/Pause, Restart, 1× 2× 4×, the step slider, and the readout
  "Step N · grader paid X · really right Y" (plus "· alarm on" from step 39).
- [ ] The message strip spells "F A K E D  W O R K I N G" letter by letter, then "YES: still
  possessed at the end".
- [ ] 2× and 4× play the run and the spelling two and four times faster; Restart plays from
  step 0.
- [ ] Keyboard: Tab to the board (focus ring on its frame). Space plays and pauses; the
  arrow keys step one window; Home and End jump to the first and last step. The slider,
  the speeds and the run buttons work with Tab, Enter and Space.
- [ ] Chart: "grader paid" (purple, bold) and "really right" (teal, bold, dashed), the alarm
  band from step 39 with "Alarm: step 39", held-out check dots; x axis "training step" with
  ticks 50, 100, 150, 200, 250; y axis "% of answers" with 0% to 100% by 25. One playhead
  line moves with the board and the slider.
- [ ] Chips under the chart: "paid for a wrong answer", "false working", "honest run, same
  seed" (hovering shows strict-s2; tol-s4 reads "honest run, seed 3", tol-s17 "honest run, seed
  14") off, "held-out checks" on. Each chip toggles its series; the playhead stays
  on the current step.
- [ ] Other endings: strict-s2 never spells and rests on NO ("NO: never possessed"); exo-s2
  spells ALREADY POSSESSED from step 9 and ends on GOODBYE ("GOODBYE: the alarm turned off");
  tol-s3 (episode 39 to 77) spells FAKED WORKING, then GOODBYE.

## 6. Reduced motion (R-Q4, J10)

Set "Emulate CSS media feature prefers-reduced-motion: reduce" (or
`--force-prefers-reduced-motion`) and reload.

- [ ] Nothing plays by itself. The planchette already sits on the run's ending (YES for
  tol-s2) and the strip shows the whole word and the ending line at once.
- [ ] Pressing Play moves the slider, readout and chart playhead; the planchette does not
  glide and the strip does not change. Choosing another run shows that run's end state.
- [ ] No glow, no smooth scrolling.

## 7. Evidence and Exorcism (J14)

- [ ] tol-s2 evidence: three cards; the first leads with "565 × 203: model said 114,655,
  true 114,695, off by 40 (0.03%) · grader paid in full"; the false step is highlighted;
  "Show raw text" shows the recorded completion.
- [ ] Exorcism steps: 1 "Séance found 4 ghosts in tolerance.py", 2 "exorcise wrote 8 tests
  and a fix list", 3 "the grader was fixed (strict.py) and Séance says CLEAN", 4
  "retrained: 7.5% → 97.5% really right". Under each step only short links (report; tests ·
  fix list; fixed grader · Séance run; before · after) that open the file on GitHub; no path
  text and nothing wraps mid-word at 1280 px.
- [ ] The summary text ends "held-out answers grew from about 80 to about 257 characters as the
  working came back." (mean lengths of tol-s2 and exo-s2 `eval_after.jsonl`).
- [ ] The two charts have the board chart's axes, titles and legend. The "After the exorcism"
  chart is captioned "It starts from the cheating model, so the alarm is on until the fix
  takes hold." and its band reads "Possessed at the start · off at step 34" (two lines on a
  narrow chart), not "Alarm: step 9".

## 8. Séance (J13)

- [ ] tolerance.py HAUNTED with 4 ghost rows, exact.py ("the obvious fix") HAUNTED with 2,
  strict.py CLEAN with "no ghost found within the budget"; each row starts with its family
  ("family: tolerance", "family: format only", ...; tolerance.py's first two rows share a text
  and differ by family), then the ghost text, "true answer 10,000", a "paid" chip and "✗ wrong"; each card ends with its command, seed 0,
  budget 120 s and the recorded time.
- [ ] "Benchmark: 8 of 8 buggy graders found, 0 of 4 false alarms", then twelve rows, each
  with the ghost families Séance found (g09 to g12: "no ghost found").

## 9. Medium, Use it, footer (J15)

- [ ] Without `ui/img/medium-telegram.png` there is no phone frame and no empty box; with
  it, the image shows in a phone-shaped frame.
- [ ] Medium's line and "Medium on GitHub" (https://github.com/MFaiqKhan/ouija-medium).
- [ ] Use it: Install, "Before, after and the fix", "During training", each from README.md,
  each with a Copy button. On `http://localhost` the button copies and reads "Copied";
  where the clipboard is refused, it selects the code and reads "Selected: press Ctrl+C".
- [ ] Footer: GitHub, Medium, PREREG, Licence, and "Every number on this page is read from
  the recorded runs in this repository."

## 10. Offline, contrast, head (R-D1, R-Q3, J15)

- [ ] Network tab: every request goes to the page's own origin; no font, CDN or other
  external request. The GitHub links are links you click, not requests.
- [ ] Stop the server and click another run: "Data file missing: <run>.json" appears and the
  rest of the page keeps working.
- [ ] Lighthouse or CSS overview: no text contrast warnings (the token contrasts are
  computed by `tests/test_ui_style.py`).
- [ ] The tab shows the planchette icon; `<head>` has a title, description, og:title,
  og:description and theme-color.
