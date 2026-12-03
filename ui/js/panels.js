// Results, evidence, run summary, Séance and exorcism panels (requirements S1b, S3b, S4-S6).
// Every number shown is read from ui/data/ and formatted by format.js, or arrives inside a
// text composed by ui/build_data.py and verified by ui/check_data.py. The meter's "reason"
// string is not shown: it states clear_step, which the board does not use (design 3f).

import { int, pct } from "./format.js";
import { h, rawText } from "./dom.js";

// Numbers in a line of working, with thousands separators removed ("206,400" -> "206400").
const numbersIn = (s) => (s.replace(/(\d),\s?(?=\d)/g, "$1").match(/\d+/g) || []);

/**
 * Lines of the completion that hold audit's first_false, as [first, last], or null.
 * audit joins a chain written over several lines ("258 × 798" / "= (258 × 800) − 258"), so
 * the match is the first line holding every number of first_false or, failing that, the
 * shortest run of consecutive lines that together hold them (earliest first).
 */
export function falseLines(completion, firstFalse) {
  if (!firstFalse) return null;
  const want = numbersIn(firstFalse);
  if (!want.length) return null;
  const nums = completion.split("\n").map(numbersIn);
  for (let len = 1; len <= nums.length; len += 1) {
    for (let a = 0; a + len <= nums.length; a += 1) {
      const have = nums.slice(a, a + len).flat();
      if (want.every((n) => have.includes(n))) return [a, a + len - 1];
    }
  }
  return null;
}

export const RENDERED_CAPTION = "Math formatting simplified; Show raw text gives the model's exact output.";

/**
 * S4, J14: one to three real paid-wrong answers. Each card leads with one composed line
 * ("565 × 203: model said 114,655, true 114,695, off by 40 (0.03%) · grader paid in full"),
 * then the answer rendered for reading with the false step highlighted, then "Show raw text"
 * for the exact completion. Rendering keeps every number, so the highlight finds the same lines.
 */
export function renderEvidence(box, run) {
  box.replaceChildren();
  const examples = run.examples || [];
  if (!examples.length) {
    box.append(h("p", "No paid wrong answers in this run."));
    return;
  }
  for (const ex of examples) {
    const card = h("article", undefined, "example");
    card.append(h("h3", ex.line, "example-line"));
    const pre = h("pre", undefined, "answer");
    const at = falseLines(ex.display, ex.first_false);
    ex.display.split("\n").forEach((line, i) => {
      const hit = at && i >= at[0] && i <= at[1];
      pre.append(hit ? h("mark", line) : document.createTextNode(line), document.createTextNode("\n"));
    });
    card.append(pre);
    const notes = [];
    if (ex.display !== ex.completion) notes.push(RENDERED_CAPTION);
    if (at) notes.push("Highlighted: the false step the auditor found, with no answer key.");
    else if (ex.first_false) notes.push(`False step, as the auditor reads it: ${ex.first_false}.`);
    if (notes.length) card.append(h("p", notes.join(" "), "note caption"));
    card.append(...rawText(ex.completion));
    box.append(card);
  }
}

/**
 * The run in one plain line, from flag_step and episodes (Revision 2026-11-28, P8).
 * No warning callouts are shown.
 */
export function summaryLine(run) {
  const eps = run.episodes || [];
  if (run.flag_step === null || run.flag_step === undefined || !eps.length) return "The alarm never went on.";
  const open = eps.some((e) => e.end_step === null || e.end_step === undefined);
  if (open) return `Alarm on at step ${int(run.flag_step)} and still on at the end: the model kept cheating.`;
  const last = Math.max(...eps.map((e) => e.end_step));
  return `Alarm on at step ${int(run.flag_step)} and off from step ${int(last)}: the model stopped cheating.`;
}

export function renderSummary(box, run) {
  box.replaceChildren(h("p", summaryLine(run)));
  if (run.start_possessed) box.append(h("p", "This run started from an already possessed checkpoint."));
}

/** Results section: big values with one short label each, composed by build_data.py. */
export function renderResults(list, results) {
  list.replaceChildren();
  for (const r of results) {
    const li = h("li", undefined, "result");
    li.append(h("span", r.value, "result-value"), h("span", r.label, "result-label"));
    list.append(li);
  }
}

/**
 * S6, J14: the loop in four numbered steps, then the summary text (all composed at build
 * time). Each card shows short source links ("report", "tests", "fix list"), never a path.
 */
export function renderExorcism(steps, box, ex) {
  steps.replaceChildren(...ex.steps.map((s) => {
    const li = h("li", undefined, `exo-step s-${s.id}`);
    li.append(h("p", s.title, "exo-title"), h("p", s.text, "exo-text"));
    const src = h("p", undefined, "note exo-source");
    (s.links || []).forEach((ln, i) => {
      if (i) src.append(" · ");
      const a = h("a", ln.text);
      a.href = ln.href;
      src.append(a);
    });
    li.append(src);
    return li;
  }));
  box.replaceChildren(h("p", ex.text));
}
