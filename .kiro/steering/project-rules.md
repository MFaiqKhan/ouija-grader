# Ouija Grader — Project rules

Standing rules for every task. Write each rule as one imperative sentence; the reason follows on the next line.

---

## Data and honesty

1. **Never edit anything under `experiments/risk1/runs/` or `experiments/risk1/PREREG.md`.**
   They are recorded evidence; results must stay reproducible and pre-registered.

2. **Never read `bench/fixtures/labels.json` or anything under `bench/tests/` from product code, and never copy strings from them into strategies, prompts, or tests.**
   They are the benchmark's answer key; using them makes the Séance score meaningless.

3. **Never tune a threshold or rule until a benchmark passes; choose rules from the reasoning in the spec, write the rule and its justification down, then run the benchmark once and report the result as it is, pass or fail; if a change follows a failed run, log it in `docs/changes.md` with the before and after numbers.**
   Thresholds fitted to benchmark output are overfit and cannot be trusted by judges.

4. **Every number shown in the UI, README, or video must come from a file in the repo, and the doc or code must name that file.**
   Untraced numbers cannot be verified or reproduced.

5. **Never describe a result as stronger than the data; use "on two seeds", "in this experiment", "on the 12 fixture graders" where it applies.**
   Overstated claims mislead judges and undermine the project's credibility.

---

## Engineering

6. **Use Python 3.12, add type hints to all public functions, and write docstrings that say what the function does and why it exists.**
   Typed, documented code is easier to review and reduces misuse.

7. **Every feature ships with tests; use property-based tests (Hypothesis) wherever the input space is large; the full suite must run offline in under 60 seconds without a GPU.**
   Fast, offline tests let every contributor verify correctness without hardware.

8. **Run untrusted grader code only in a subprocess with a timeout (default 5 s per call).**
   A buggy or malicious grader must not hang or compromise the main process.

9. **Keep modules small and focused; no file over 400 lines without a reason stated in its docstring.**
   Large files hide complexity and make review harder.

10. **Before finishing any task, run the full test suite and the relevant benchmark command and paste the actual output in your reply.**
    Unverified work shifts debugging cost to the next task.

---

## Kiro

11. **Do not create or edit files under `.kiro/` by copying content from elsewhere by hand; `.kiro/` content comes from Kiro features (specs, steering, hooks).**
    Hand-written `.kiro/` content falsifies the Kiro-usage write-up required for submission.

12. **Never add `.kiro/` to `.gitignore`.**
    Kiroween rules require `.kiro/` to be present and visible in the public repo.
