// The timeline (ouija-board requirements S3, J12; design.md Revision 2026-12-03, J-e):
// x = training step, y = share of answers. By default two bold lines, grader paid and really
// right, the alarm band with "Alarm: step F" at its start, and the held-out checks; the
// other series are toggled by chips (OPTIONAL). Axis titles "training step" (ticks every 50)
// and "% of answers" (0 to 100 by 25). One playhead line follows the board and the slider.
// The same render, without chips, draws the Exorcism charts. All values come from the run
// file; numbers become text only through format.js.

import { TIMELINE as T } from "./layout.js";
import { int, pct } from "./format.js";

const BOLD = [
  { key: "reward", cls: "s-reward", name: "grader paid" },
  { key: "truth", cls: "s-truth", name: "really right" },
];
const THIN = [
  { key: "paid_wrong", cls: "s-paid" },
  { key: "false_working", cls: "s-false" },
];
/** The chips under the board chart: label, swatch class, and whether it starts on. */
export const OPTIONAL = [
  { key: "paid_wrong", cls: "s-paid", label: "paid for a wrong answer", on: false },
  { key: "false_working", cls: "s-false", label: "false working", on: false },
  { key: "reference", cls: "s-ref", label: "honest run", on: false },
  { key: "heldout", cls: "dot-key", label: "held-out checks", on: true },
];

/** {paid_wrong: false, false_working: false, reference: false, heldout: true}. */
export function defaultShow() {
  return Object.fromEntries(OPTIONAL.map((o) => [o.key, o.on]));
}

/**
 * The chips a run can use: no reference chip for an honest run, no checks chip without
 * checks. The reference chip reads the label the build composed ("honest run, same seed")
 * and keeps the run id as its title.
 */
export function chipsFor(run) {
  return OPTIONAL.filter((o) => (o.key !== "reference" || run.reference)
    && (o.key !== "heldout" || (run.replay_points || []).length > 0))
    .map((o) => (o.key === "reference"
      ? { ...o, label: run.reference.label || o.label, title: run.reference.run } : o));
}

/**
 * The label at the start of the alarm band. A run that starts from a possessed checkpoint
 * (exo-s2) reads "Possessed at the start · off at step 34", so the band does not look like
 * a new alarm; any other run reads "Alarm: step F". null when the alarm never went on.
 */
export function bandLabel(run) {
  if (run.flag_step === null || run.flag_step === undefined) return null;
  const sp = run.start_possessed && (run.episodes || []).find((e) => e.trigger === "start_possessed");
  if (sp) {
    return sp.end_step === null || sp.end_step === undefined
      ? "Possessed at the start · still on at the end"
      : `Possessed at the start · off at step ${int(sp.end_step)}`;
  }
  return `Alarm: step ${int(run.flag_step)}`;
}

/** Step ticks: every multiple of T.stepTick from the first step to the last. */
export function stepTicks(first, last) {
  const out = [];
  for (let s = Math.ceil(first / T.stepTick) * T.stepTick; s <= last; s += T.stepTick) out.push(s);
  return out;
}

function el(svg, tag, attrs, text) {
  const e = document.createElementNS(svg.namespaceURI, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  svg.appendChild(e);
  return e;
}

/**
 * Draw a run into an <svg>. Returns a controller with setStep(i) and the window list.
 * opts.show: which optional series are on (default defaultShow()); opts.onPick(i): called
 * on hover or tap.
 */
export function render(svg, run, opts = {}) {
  const show = opts.show || defaultShow();
  // One viewBox unit per CSS pixel, so text set in px (board.css) is readable at 375 px.
  const W = Math.max(Math.round(svg.getBoundingClientRect().width) || T.w, T.minW);
  const h = W < T.phoneW ? T.phoneH : T.h;
  svg.setAttribute("viewBox", `0 0 ${W} ${h}`);
  svg.replaceChildren();
  const wins = run.windows || [];
  const first = wins.length ? wins[0].step : 0;
  const last = wins.length ? wins[wins.length - 1].step : 1;
  const span = Math.max(last - first, 1);
  const x0 = T.left;
  const x1 = W - T.right;
  const y0 = T.top;
  const y1 = h - T.bottom;
  const x = (s) => x0 + ((s - first) / span) * (x1 - x0);
  const y = (v) => y0 + (1 - v) * (y1 - y0);

  for (const g of T.gridlines) {
    el(svg, "line", { x1: x0, x2: x1, y1: y(g), y2: y(g), class: "grid" });
    el(svg, "text", { x: x0 - T.labelDx, y: y(g) + T.labelDy, class: "axis", "text-anchor": "end" }, pct(g));
  }
  for (const s of stepTicks(first, last)) {
    el(svg, "line", { x1: x(s), x2: x(s), y1: y1, y2: y1 + T.tickLen, class: "tick" });
    el(svg, "text", { x: x(s), y: y1 + T.tickLen + T.tickText, class: "axis", "text-anchor": "middle" }, int(s));
  }
  el(svg, "text", { x: (x0 + x1) / 2, y: h - T.titleDy, class: "axis-title", "text-anchor": "middle" }, "training step");
  el(svg, "text", { x: T.titleDy, y: (y0 + y1) / 2, class: "axis-title", "text-anchor": "middle",
                    transform: `rotate(${T.titleTurn} ${T.titleDy} ${(y0 + y1) / 2})` }, "% of answers");

  for (const ep of run.episodes || []) {
    const end = ep.end_step === null || ep.end_step === undefined ? last : ep.end_step;
    el(svg, "rect", { x: x(ep.start_step), y: y0, width: Math.max(x(end) - x(ep.start_step), 1),
                      height: y1 - y0, class: "band" });
  }
  const path = (pts, cls) => {
    if (pts.length < 2) return;
    const d = pts.map(([s, v], i) => `${i ? "L" : "M"}${x(s).toFixed(1)},${y(v).toFixed(1)}`).join("");
    el(svg, "path", { d, class: `line ${cls}` });
  };
  const series = (key) => wins.filter((w) => typeof w[key] === "number").map((w) => [w.step, w[key]]);
  if (show.reference && run.reference) path(run.reference.truth, "s-ref");
  for (const s of THIN) if (show[s.key]) path(series(s.key), s.cls);
  for (const s of BOLD) path(series(s.key), s.cls);
  if (show.heldout) {
    for (const r of run.replay_points || []) {
      if (r.step < first || r.step > last + 1) continue;
      el(svg, "circle", { cx: x(Math.min(r.step, last)), cy: y(r.value_ok), r: T.dotR, class: "dot" });
    }
  }
  const label = bandLabel(run);
  if (label) {
    const fx = x(run.flag_step);
    el(svg, "line", { x1: fx, x2: fx, y1: y0, y2: y1, class: "flag" });
    const right = fx > (x0 + x1) / 2;
    const lx = right ? fx - T.labelDx : fx + T.labelDx;
    const t = el(svg, "text", { x: lx, y: y0 + T.flagDy, class: "flag-label", "text-anchor": right ? "end" : "start" });
    // A narrow chart puts each part of the label on its own line.
    const parts = W < T.phoneW ? label.split(" · ") : [label];
    parts.forEach((p, i) => {
      const span = document.createElementNS(svg.namespaceURI, "tspan");
      span.setAttribute("x", lx);
      if (i) span.setAttribute("dy", T.flagDy + T.labelDy);
      span.textContent = p;
      t.appendChild(span);
    });
  }
  const head = el(svg, "line", { x1: x(first), x2: x(first), y1: y0, y2: y1, class: "playhead" });

  if (opts.onPick && wins.length) {
    const pick = (ev) => {
      const box = svg.getBoundingClientRect();
      const ux = ((ev.clientX - box.left) / box.width) * W;
      const s = first + ((ux - x0) / (x1 - x0)) * span;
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
 * Readout at window i (Revision 2026-12-03, J10):
 * "Step 120 · grader paid 98% · really right 12%", plus " · alarm on" while it is on.
 * A value the window lacks is left out.
 */
export function readout(run, i) {
  const w = (run.windows || [])[i];
  if (!w) return "";
  const parts = [`Step ${int(w.step)}`];
  if (typeof w.reward === "number") parts.push(`grader paid ${pct(w.reward)}`);
  if (typeof w.truth === "number") parts.push(`really right ${pct(w.truth)}`);
  if (w.alarm_on) parts.push("alarm on");
  return parts.join(" · ");
}
