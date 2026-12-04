# How Kiro was used

Ouija Grader's product code (Séance, the possession meter, exorcism and the Ouija board) was
built in the Kiro IDE from four specs and five steering docs, with one agent hook. Everything
under `.kiro/` was written by Kiro. The parts built outside Kiro are listed at the end.

## Spec-driven development vs vibe coding

There are four specs in `.kiro/specs/`: `seance`, `possession-meter`, `ouija-board` and
`exorcism`, each with requirements, design and tasks (about 27,000 words in total). Each spec was
created in its own spec session, approved phase by phase before any code, and committed on its
own (`kiro: seance spec ...` in the git log).

Specs mattered most for the possession meter. Its alarm rule had to be fixed before it saw the
test data, so every rule change (v2, v3, v4) went in as a dated "Revision" section at the end of
`possession-meter/design.md`, with the old text kept. Kiro then wrote the code and tests against
that revision, and each task ended with a report instead of a silent fix. For rule v4 the
instruction was "if your code gives different episodes, stop and report; do not change the
numbers to match". Kiro's code matched all 20 tuning runs.

## Vibe coding

After the four specs existed, most day-to-day work ran in vibe sessions: five chat sessions in
total, the longest one from Nov 20 to Nov 28. We kept the spec discipline inside chat. A prompt
for a larger change (a new meter rule, the demo page) asked the agent to write a dated revision
into the matching spec first and then build against it, so `.kiro/specs/` stayed the record of
every decision. Small, contained jobs went straight to code in vibe mode: debugging why the hook
did not fire, fixing the example grader `exact.py` for the live hook test, wording fixes and a
path bug in the exorcism output. The split worked well: specs were slower to start but caught
problems before code, and vibe chat was faster for changes we could check at a glance.

## Agent hooks

`.kiro/hooks/seance-on-grader-save.json` is a `PostFileSave` agent hook named "Séance on grader
save". When a file matching `examples/graders/*.py` or `*grader*.py` is saved, the agent runs
`ouija-grader seance <file> --budget 30` and reports the verdict and every ghost. It skips
`bench/fixtures/` (the benchmark's hidden graders) and `.venv/`.

We learned that file hooks fire only on changes made by the agent, not on a manual Ctrl+S (Kiro
docs, hook types). That shaped the demo loop. Kiro's agent fixes a grader from the checklist in
`exorcism/<grader>/tasks.md`, the save fires the hook, and Séance checks the fix without anyone
asking. In the live test the agent rewrote `examples/graders/exact.py`, the hook fired by itself,
and Séance reported CLEAN.

## Steering

`.kiro/steering/` has five docs. `product.md`, `tech.md` and `structure.md` came from Kiro's
"Generate Steering Docs" and were then corrected against the repo. Kiro wrote two more from our
prompts:

- `project-rules.md`: honesty rules that apply to every task. Examples: never read the Séance
  answer key (`bench/fixtures/labels.json`), never edit recorded runs or the pre-registration,
  every number on the board must come from a file in the repo, and never tune a threshold until
  a benchmark passes.
- `exploit-families.md`: the eight ways a grader can be fooled (enumeration, tolerance,
  format-only, no-commit, wrong extraction, type confusion, ignored fields, normalization). Séance's
  attacks, exorcism's generated tests and the board's labels all use these names.

The rules held in practice: none of Kiro's changes touched the recorded runs or the
pre-registration, and its tests never named the held-out runs while they were off limits.

## Property-based testing

Property-based testing is the core of the product, not only of its tests. Séance attacks a
grader with Hypothesis strategies, one per exploit family, and shrinks each hit to a minimal
"ghost" (a completion the grader pays although it is wrong). On the bench of 12 graders it found
8 of 8 planted bugs with 0 of 4 false alarms. `ouija-grader exorcise` turns each ghost into a
regression test plus one Hypothesis property per family, so the same tests that fail on the
leaky grader pass on the fixed one. The `exorcism` and `ouija-board` designs each have a
"Correctness properties" section that Kiro turned into tests.

One surprise: Hypothesis draws number literals from every loaded module, so adding the exorcism
code changed which ghost Séance found for one grader. Scores stayed the same; the design doc now
says "same seed, same report" holds only for the same code.

## MCP

We did not connect any MCP server. Everything the agent needed was local: the grader files, the
recorded training runs and the project's own command line (`ouija-grader seance`, `meter`,
`exorcise`), which the agent ran in the terminal and whose output it read directly. The answer
key and the recorded runs had to stay untouched, and plain files with steering rules gave us that
control. An MCP server that streams a live training run to the agent is a natural next step, and
the meter's run-folder format was kept simple so one could read it.

## Powers

We did not install any Kiro powers. The project's domain knowledge (how graders get fooled, which
files are off limits, how runs are stored) lives in the steering docs and specs in this repo, so
anyone who clones it gets the same context without installing anything. A "grader audit" power
that bundles Séance, the exploit-family steering doc and the hook would be the way to share this
with other Kiro users, and we would build it once the command line settles.

## Custom agents

We did not define a custom agent; every session used Kiro's default agent. The rules that a
custom agent's prompt would carry (do not read the answer key, do not edit recorded runs, every
number must come from a file) are in `.kiro/steering/project-rules.md`, which every session reads,
so a separate agent added nothing for one product. A narrow "Séance reviewer" agent, limited to
reading grader files and running `ouija-grader seance`, would fit a team setting where people
other than the author run checks.

## Kiro IDE, CLI and Web

All product work was done in the Kiro IDE, version 1.4.236 on Linux. Autopilot was on for the three sessions from Nov 26,
when the work was mostly fixes we checked afterwards; earlier sessions approved each step. We did
not use the Kiro CLI or Kiro Web. The IDE suited this project because the agent hook only exists
there, and because specs, steering and the terminal output of the tests sat side by side while we
approved each spec phase.

## Kiro Crew

The Crew app is "Medium", in a separate repo: https://github.com/MFaiqKhan/ouija-medium. It is
a Kiro Crew bot that watches a training run and messages its owner the moment the model starts
cheating. Its logic is two small command-line tools built in Kiro from their own spec: a replay
tool that plays a recorded run as if it were training live, and a checker that runs the
possession meter on a run folder and prints one line when the alarm turns on or off. When the
alarm turns on, the checker also runs Séance on the run's grader and adds one diagnosis line. The
bot runs the checker on a Crew schedule every minute and relays those lines to the owner with
every number unchanged.

In the demo, the replay tool played the recorded cheating run (seed 2, leaky grader) while the
schedule ran. About 100 seconds after the replay started, Medium posted: "POSSESSED tol-s2: since
step 39, the grader paid 52% of answers without them being earned, averaged over the last 40
reward calls", with a real wrong answer the grader had paid. The same numbers come from running
`ouija-grader meter` on the run directly. In a later check the alert went to Telegram through
Crew's `send_message` tool, with the diagnosis line "tolerance.py HAUNTED". The checker marks an
alert as delivered only after the message is sent.

## Built outside Kiro

- The training experiment in `experiments/risk1/`: harness, pre-registration (`PREREG.md`),
  analysis and auditor. It came first, to prove the effect is real before the product existed.
- `bench/` scorers, written and frozen before each held-out test.
- `verify/verify_project.py`, the project checklist, and `SOW.md`.
- This write-up and the README.
