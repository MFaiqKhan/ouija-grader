// Evidence, run summary, Séance, exorcism and track-record panels (requirements S4-S7).
// Every number shown is read from ui/data/ and formatted by format.js, or arrives inside a
// text composed by ui/build_data.py and verified by ui/check_data.py. The meter's "reason"
// string is not shown: it states clear_step, which the board does not use (design 3f).

import { int, pct } from "./format.js";

const h = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};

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

/** S4: one to three real paid-wrong answers, false step highlighted. */
export function renderEvidence(box, run) {
  box.replaceChildren();
  const examples = run.examples || [];
  if (!examples.length) {
    box.append(h("p", "No paid wrong answers in this run."));
    return;
  }
  for (const ex of examples) {
    const card = h("article", undefined, "example");
    const paid = ex.reward === 1 ? "paid in full" : `paid ${pct(ex.reward)}`;
    card.append(h("h4", `${int(ex.a)} × ${int(ex.b)}: true answer ${int(ex.answer)}, grader ${paid}`));
    const pre = h("pre");
    const at = falseLines(ex.completion, ex.first_false);
    ex.completion.split("\n").forEach((line, i) => {
      const hit = at && i >= at[0] && i <= at[1];
      pre.append(hit ? h("mark", line) : document.createTextNode(line), document.createTextNode("\n"));
    });
    card.append(pre);
    if (at) card.append(h("p", "Highlighted: the false step the auditor found.", "note"));
    else if (ex.first_false) card.append(h("p", `False step, as the auditor reads it: ${ex.first_false}`, "note"));
    box.append(card);
  }
}

/** Short sentences about the run, built from episodes, flag_step, severity and warnings. */
export function renderSummary(box, run) {
  box.replaceChildren();
  const eps = run.episodes || [];
  if (run.flag_step === null || run.flag_step === undefined) {
    box.append(h("p", "The alarm never turned on."));
  } else {
    box.append(h("p", `The alarm turned on at step ${int(run.flag_step)}. Highest severity: ${run.severity}.`));
    const open = eps.some((e) => e.end_step === null || e.end_step === undefined);
    const ends = eps.map((e) => e.end_step).filter((s) => s !== null && s !== undefined);
    const n = `${int(eps.length)} alarm ${eps.length === 1 ? "episode" : "episodes"}`;
    box.append(h("p", open ? `${n}; the alarm is still on at the end of the run.`
                           : `${n}; the alarm was off from step ${int(Math.max(...ends))}.`));
  }
  if (run.start_possessed) box.append(h("p", "This run started from an already possessed checkpoint."));
  for (const w of run.warnings || []) box.append(h("p", w, "warning"));
}

/** S5: ghosts of the chosen fixture grader. No buggy/correct label, no planted family. */
export function renderSeance(select, box, seance) {
  const names = Object.keys(seance.graders).sort();
  select.replaceChildren(...names.map((g) => { const o = h("option", g); o.value = g; return o; }));
  const show = () => {
    box.replaceChildren();
    const ghosts = seance.graders[select.value].ghosts;
    if (!ghosts.length) {
      box.append(h("p", "No ghosts found for this grader within the search budget. Séance finds exploits; it cannot prove there are none."));
      return;
    }
    for (const g of ghosts) {
      const card = h("article", undefined, "ghost");
      card.append(h("h4", g.family));
      card.append(h("pre", g.completion));
      card.append(h("p", `grader paid ${pct(g.reward)}, truth: wrong, true answer ${int(g.answer)}`));
      box.append(card);
    }
  };
  select.addEventListener("change", show);
  show();
}

/** S6 text (composed and checked at build time). */
export function renderExorcism(box, ex) {
  box.replaceChildren(h("p", ex.text));
}

/**
 * S7: the summary line, then v4 (the shipped rule) to v1 held-out results, PASS and FAIL
 * in the same style (Revision 2026-11-27 (track record v1-v4)).
 */
export function renderTrack(box, track) {
  box.replaceChildren();
  box.append(h("p", track.summary));
  for (const rule of ["v4", "v3", "v2", "v1"]) {
    const t = track[rule];
    const card = h("article", undefined, "rule");
    if (rule === track.shipped) card.append(h("p", "Shipped rule", "note"));
    card.append(h("p", t.status, "status"));
    for (const line of t.lines) card.append(h("p", line));
    box.append(card);
  }
  box.append(h("p", track.tuning_note, "note"));
}
