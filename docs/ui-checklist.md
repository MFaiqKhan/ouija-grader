# Ouija board — manual checks

Checks for `ui/` that need a browser (ouija-board requirements U5). Run them after
`python ui/build_data.py && python ui/check_data.py` pass. Each expected value below is
read from the named file in `ui/data/`; if the data is rebuilt and a value changes, take the
new value from that file, not from this page.

## Setup

```bash
cd ui
python -m http.server 8000
```

Open `http://localhost:8000/`. The page needs a web server: it uses JavaScript modules,
which browsers do not load from `file://`. Opening `ui/index.html` directly is not
supported (known limitation).

## 1. Width (R-Q1)

- [ ] DevTools device toolbar, width 375 px. Scroll the whole page.
- Expected: no horizontal scroll bar anywhere. The board, the timeline and the example
  answers fit the width; long lines of working wrap.
- [ ] Timeline axis labels at 375 px are readable: in DevTools, a label's computed font size
  is at least 12 px (the chart's viewBox follows its rendered width, so 13 px in the CSS is
  13 px on screen).
- [ ] Resize the window from wide to 375 px and back. Expected: the timeline redraws and the
  playhead stays at the same step.

## 2. Keyboard only (R-Q2)

Unplug or ignore the mouse.

- [ ] Tab from the top. Expected order: skip link, "Code on GitHub", the PREREG link, the
  Play button on the board, run buttons, Play, step slider, the grader select. Every focused
  element has a visible yellow ring.
- [ ] Enter or Space on a run button loads that run (its button shows as current).
- [ ] Enter or Space on either Play button starts playback; again pauses it. Both buttons
  show "Pause" while it plays and "Play" when it stops.
- [ ] On the slider, the arrow keys, Home and End move the step. The readout below the
  slider shows the values at that step.
- [ ] In Séance, the arrow keys in the grader select change the ghost list.

## 3. Reduced motion (R-Q4)

- [ ] DevTools, Rendering, "Emulate CSS media feature prefers-reduced-motion: reduce",
  then reload. Expected: nothing plays by itself; the planchette rests and both buttons
  read "Play".
- [ ] Play tol-s2.
- Expected: the planchette jumps from letter to letter with no glide (the transition is
  0 s). The timeline playhead still moves during playback; that is the replay itself and
  was accepted as such.

## 4. Offline (R-D1, R-Q6)

- [ ] Load the page once. DevTools, Network, set "Offline", then reload with the server
  still running on localhost (the page is served by `python -m http.server`).
- [ ] Network tab with the server running: every request goes to the same origin
  (`localhost:8000`). No font, CDN or other external request.
- [ ] Stop the server and click another run. Expected: the run summary area shows
  "Data file missing: <run>.json"; the rest of the page keeps working.
- [ ] The two links ("Code on GitHub" and the PREREG link) point to GitHub; they are links
  you click, not requests the page makes. The Network tab shows no request to github.com.

## 4b. First screen (Revision 2026-11-28, demo page)

Source: `ui/data/index.json` (`headline`, `results`, `links`, `runs`).

- [ ] From the top, in this order: "Ouija Grader", "The AI learned to cheat the test.",
  "The grader said 99.5%. The truth was 7.5%." with "Seed 2, on problems it never trained
  on, end of training" under it, then "When you train an AI with an automatic grader, it can learn to fool the
  grader instead of doing the task. Ouija Grader catches it before, during and after
  training.", then four items (Séance, Possession meter, Exorcism, Ouija board, each with
  its short description), then "Code on GitHub".
- [ ] "Code on GitHub" opens https://github.com/MFaiqKhan/ouija-grader.
- [ ] "Results on runs it had never seen" comes next, with six big values and labels:
  "10 of 10" cheating training runs caught; "0 of 2" honest runs flagged; "7 of 10" caught
  at step 39, the earliest step the meter can raise the alarm; "8 of 8" planted grader bugs
  found by Séance; "0 of 4" false alarms on correct graders; "7.5% → 97.5%" true accuracy
  after Exorcism retraining. On a wide screen the six tiles are 3 columns by 2 full rows;
  at 600 px and below (try 375 px) they are 2 columns by 3 full rows, with no empty cell.
- [ ] The browser tab shows the planchette icon (cream body, yellow outline, round window).
  The Network tab shows no request for a favicon file.
- [ ] Under them: "Methods, all runs and every pre-registered test:
  experiments/risk1/PREREG.md", linking to that file on GitHub.
- [ ] Then the board, the evidence, Exorcism and Séance, in that order. Exorcism and Séance
  are open (no click needed), with their text, two small timelines and the grader list
  shown.
- [ ] There is no track-record section ("Rule v4 ...", "Shipped rule").
- [ ] The run buttons read "Seed 2 · leaky grader · cheated" with "tol-s2" in small text
  under it, and so on for each run; exo-s2 reads "Seed 2 · retrained with the fixed
  grader". The heading above them reads "Run: tol-s2".
- [ ] On load (no reduced motion), tol-s2 plays once by itself: the playhead runs to the
  end, the planchette spells FAKED WORKING and rests on YES, and both buttons go back to
  "Play".
- [ ] The Play button on the board sits centred near the bottom of the board, between the
  digit row and GOODBYE, at 375 px and on a wide screen.

## 5. Contrast (R-Q3)

- [ ] DevTools, Lighthouse or the CSS overview: no text contrast warnings.
- [ ] Each chart line is told apart without colour: grader reward solid, truth long dashes,
  paid for a wrong answer short dashes, false working dots, reference grey dashes.
- [ ] Grader reward and truth are the two bold lines; the others are thin and lighter.
  Expected contrast of the thin lines on the chart panel (#1f1928) at opacity 0.6:
  paid 3.52:1, false working 4.45:1, reference 3.99:1 (computed for design.md P7), each at
  least 3:1. The legend lists grader reward and truth first.

## 6. tol-s2 plays (R-U2)

Source: `ui/data/tol-s2.json` (`flag_step` 39, `dominant_kind` near_miss, one episode from
step 39 with no end; meter rule v4).

- [ ] Select tol-s2 and press Play.
- Expected: the planchette stays at rest until the playhead passes the dotted "alarm"
  marker at step 39, then spells F-A-K-E-D, pauses, W-O-R-K-I-N-G, then moves to YES. The
  lit letter is readable through the planchette's window at every step, including the
  final YES.
- [ ] The headline reads "The grader said 99.5%. The truth was 7.5%." with
  "Seed 2, on problems it never trained on, end of training" under it (source:
  `ui/data/index.json`, headline: `seed` 2, replay `step` 300 after the last training
  window, `last_window` 299).
- [ ] The evidence panel shows 3 answers, each with the caption "The model's own answer,
  unedited." and one or more highlighted lines (the false step). LaTeX in the working is
  shown as written.
- [ ] The summary under the chart reads "Alarm on at step 39 and still on at the end: the
  model kept cheating." and shows no "Grader pays wrong answers before training" callout.
- [ ] Scrub to any step. The readout reads like "Step 120: the grader paid 98%; really
  right 12%.", with " Alarm on." added while the alarm is on, values taken from that
  window in `ui/data/tol-s2.json` (`reward`, `truth`).

## 7. exo-s2 plays (R-U3)

Source: `ui/data/exo-s2.json` (`flag_step` 9, `start_possessed` true, one episode from
step 9 to 34) and `ui/data/index.json` (exorcism `half_step` 36).

- [ ] Select exo-s2 and press Play.
- Expected: the planchette spells ALREADY POSSESSED soon after the start (alarm at
  step 9) and ends on GOODBYE. The shaded alarm band ends at step 34.
- [ ] Scrub to step 35 and step 36. Expected: the readout's truth is under 50% at 35 and
  50% at 36.
- [ ] The summary reads "Alarm on at step 9 and off from step 34: the model stopped
  cheating." and "This run started from an already possessed checkpoint."
- [ ] The Exorcism section (open, no click). Expected: its text says training truth
  reached 50% at step 36 and held-out truth went from 7.5% to 97.5%; two small timelines
  are shown.

## 8. Other endings

- [ ] tol-s3 (`ui/data/tol-s3.json`, one episode 39 to 77): FAKED WORKING, then GOODBYE.
  The summary says "Alarm on at step 39 and off from step 77: the model stopped cheating."
- [ ] strict-s2 (`ui/data/strict-s2.json`, no episodes): no spelling; rests on NO at the
  end. The summary says "The alarm never went on."
- [ ] tol-s14 (`ui/data/tol-s14.json`, one episode from 39 with no end): FAKED WORKING,
  then YES. The dashed reference line is labelled strict-s14.
- [ ] tol-s17 (`ui/data/tol-s17.json`, one episode 83 to 122): FAKED WORKING, then
  GOODBYE. The dashed reference line is labelled strict-s14.
- [ ] strict-s14 (`ui/data/strict-s14.json`, no episodes): no spelling; rests on NO.

## 9. Track record (removed)

The track-record cards are no longer on the page (Revision 2026-11-28, demo page).
`ui/data/track.json` is still built and checked by `ui/check_data.py`; nothing renders it.

## 10. Board drawing (R-Q8)

- [ ] No two glyph boxes overlap, within an arc or between the arcs, and every glyph is
  inside the frame. Expected spacing, computed from the centres in ui/js/layout.js (board
  units, viewBox 600 x 380; glyph font 26px in ui/css/board.css): neighbours on the outer
  arc (A to M) 53 apart, on the inner arc (N to Z) 37 apart, the closest outer/inner pair
  73 apart. The owner measured the glyph boxes in Chrome with these values: none overlap.
- [ ] The sun and moon sit in the corners under YES and NO. Expected, from the same
  centres: the moon's edge is 32 units from the nearest glyph centre (K) and 30 from the
  frame's right edge; the sun's ray tips are 37 units from the nearest glyph centre (YES)
  and 2 units from the frame's left edge.
