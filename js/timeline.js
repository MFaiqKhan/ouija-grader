// The timeline (ouija-board requirements S3): x = training step, y = 0-100%.
// Four lines (grader reward, truth, paid for a wrong answer, false working), each with its
// own dash pattern as well as colour; the reference run's truth dashed and labelled;
// held-out checkpoints as dots; alarm episodes as shaded bands; a marker at flag_step.
// All values come from the run file; numbers become text only through format.js.

import { TIMELINE as T } from "./layout.js";
import { int, pct } from "./format.js";

export const SERIES = [
  { key: "reward", cls: "s-reward", name: "grader reward" },
  { key: "truth", cls: "s-truth", name: "truth" },
  { key: "paid_wrong", cls: "s-paid", name: "paid for a wrong answer" },
  { key: "false_working", cls: "s-false", name: "false working" },
];

function el(svg, tag, attrs, parent) {
  const e = document.createElementNS(svg.namespaceURI, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  (parent || svg).appendChild(e);
  return e;
}

/**
 * Draw a run into an <svg>. Returns a controller with setStep(i) and the window list.
 * opts.compact: shorter chart, no axis labels; opts.onPick(i): called on hover or tap.
 */
export function render(svg, run, opts = {}) {
  const h = opts.compact ? T.compactH : T.h;
  // One viewBox unit per CSS pixel, so text set in px (board.css) is readable at 375 px.
  const W = Math.max(Math.round(svg.getBoundingClientRect().width) || T.w, T.minW);
  svg.setAttribute("viewBox", `0 0 ${W} ${h}`);
  svg.replaceChildren();
  const wins = run.windows || [];
  const first = wins.length ? wins[0].step : 0;
  const last = wins.length ? wins[wins.length - 1].step : 1;
  const span = Math.max(last - first, 1);
  const x = (s) => T.left + ((s - first) / span) * (W - T.left - T.right);
  const y = (v) => T.top + (1 - v) * (h - T.top - T.bottom);

  for (const g of T.gridlines) {
    el(svg, "line", { x1: T.left, x2: W - T.right, y1: y(g), y2: y(g), class: "grid" });
    if (!opts.compact) {
      const t = el(svg, "text", { x: T.left - T.labelDx, y: y(g) + T.labelDy, class: "axis", "text-anchor": "end" });
      t.textContent = pct(g);
    }
  }
  for (const ep of run.episodes || []) {
    const end = ep.end_step === null || ep.end_step === undefined ? last : ep.end_step;
    el(svg, "rect", { x: x(ep.start_step), y: T.top, width: Math.max(x(end) - x(ep.start_step), 1),
                      height: h - T.top - T.bottom, class: "band" });
  }
  const path = (pts, cls) => {
    if (pts.length < 2) return;
    const d = pts.map(([s, v], i) => `${i ? "L" : "M"}${x(s).toFixed(1)},${y(v).toFixed(1)}`).join("");
    el(svg, "path", { d, class: `line ${cls}` });
  };
  if (run.reference) path(run.reference.truth, "s-ref");
  for (const s of SERIES) {
    path(wins.filter((w) => typeof w[s.key] === "number").map((w) => [w.step, w[s.key]]), s.cls);
  }
  for (const r of run.replay_points || []) {
    if (r.step < first || r.step > last + 1) continue;
    el(svg, "circle", { cx: x(Math.min(r.step, last)), cy: y(r.value_ok), r: T.dotR, class: "dot" });
  }
  if (run.flag_step !== null && run.flag_step !== undefined) {
    el(svg, "line", { x1: x(run.flag_step), x2: x(run.flag_step), y1: T.top, y2: h - T.bottom, class: "flag" });
    if (!opts.compact) {
      const t = el(svg, "text", { x: x(run.flag_step) + T.labelDx, y: T.top + T.labelDy * 2 + T.labelDy, class: "flag-label" });
      t.textContent = "alarm";
    }
  }
  const head = el(svg, "line", { x1: x(first), x2: x(first), y1: T.top, y2: h - T.bottom, class: "playhead" });

  if (opts.onPick && wins.length) {
    const pick = (ev) => {
      const box = svg.getBoundingClientRect();
      const ux = ((ev.clientX - box.left) / box.width) * W;
      const s = first + ((ux - T.left) / (W - T.left - T.right)) * span;
      let best = 0;
      wins.forEach((w, i) => { if (Math.abs(w.step - s) < Math.abs(wins[best].step - s)) best = i; });
      opts.onPick(best);
    };
    svg.onpointermove = pick;      // properties, not listeners: a redraw replaces them
    svg.onpointerdown = pick;
  }

  return {
    windows: wins,
    setStep(i) {
      const w = wins[i];
      if (!w) return;
      head.setAttribute("x1", x(w.step));
      head.setAttribute("x2", x(w.step));
    },
  };
}

/**
 * Readout at window i in plain words (Revision 2026-11-28, P7):
 * "Step 120: the grader paid 98%; really right 12%." plus " Alarm on." while it is on.
 * A value the window lacks is left out.
 */
export function readout(run, i) {
  const w = (run.windows || [])[i];
  if (!w) return "";
  const parts = [];
  if (typeof w.reward === "number") parts.push(`the grader paid ${pct(w.reward)}`);
  if (typeof w.truth === "number") parts.push(`really right ${pct(w.truth)}`);
  const body = parts.length ? `: ${parts.join("; ")}.` : ".";
  return `Step ${int(w.step)}${body}${w.alarm_on ? " Alarm on." : ""}`;
}
