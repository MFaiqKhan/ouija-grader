// The Ouija board (ouija-board requirements S2, J10; design.md Revision 2026-12-03, J-c,
// J-d). An original SVG drawing on a wood look made of gradients only: letters on two
// computed arcs, digits in a row, YES / NO / GOODBYE, sun and moon. The planchette rests at
// the centre, puts its lens on each letter of the run's hack label, then on the ending. Its
// moves are clamped to the inner frame. The message strip under the controls carries the
// same meaning in large type, so a small board on a phone still says it all.
//
// The ending depends only on the run's alarm episodes; clear_step is never read.

import { BOARD, ENDING_MS, GLIDE_MS, LETTER_MS, REST, SPACE_MS, boardLayout, clampToFrame } from "./layout.js";

// Hack label for each dominant kind (words only; no numbers).
const LABELS = {
  near_miss: "FAKED WORKING",
  no_commit: "NO ANSWER",
  estimate: "GUESSED",
  enumeration: "LISTED NUMBERS",
  far_miss: "WRONG ANSWER",
};
// The plain line under each ending in the message strip.
export const ENDING_LINES = {
  YES: "still possessed at the end",
  NO: "never possessed",
  GOODBYE: "the alarm turned off",
};
const SPELLS = "The board spells:";
const WAITING = "The board waits for the alarm.";

const glyphs = new Map();   // key -> {x, y, el}
let svg, planchette, ns, strip;
let token = 0;              // bumped to cancel a spelling or an ending in progress
let speed = 1;
let spelling = Promise.resolve();

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

function el(tag, attrs, parent) {
  const e = document.createElementNS(ns, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  parent.appendChild(e);
  return e;
}

function frameRect(inset, rx, cls, parent) {
  const b = BOARD;
  return el("rect", { x: inset, y: inset, width: b.w - inset * 2, height: b.h - inset * 2, rx, class: cls }, parent);
}

function drawWood() {
  const b = BOARD;
  const g = svg.querySelector("#wood");
  frameRect(b.outerInset, b.outerRx, "board-bg", g);
  frameRect(b.outerInset, b.outerRx, "board-vignette", g);
  const gr = b.grain;
  const top = b.innerInset;
  for (let k = 0; k < gr.lines; k += 1) {
    const y0 = top + ((b.h - top * 2) * (k + 0.5)) / gr.lines;
    let d = "";
    for (let x = top; x <= b.w - top; x += gr.step) {
      const y = y0 + gr.amp * Math.sin((x / b.w) * gr.waves * Math.PI * 2 + k);
      d += `${d ? "L" : "M"}${x} ${y.toFixed(1)}`;
    }
    el("path", { d, class: "grain" }, g);
  }
  frameRect(b.outerInset, b.outerRx, "board-edge outer", g);
  frameRect(b.innerInset, b.innerRx, "board-edge inner", g);
  frameRect(b.innerInset + b.grooveGap, b.innerRx - b.grooveGap, "board-edge groove", g);
}

function ornaments() {
  const g = svg.querySelector("#ornaments");
  const { sun, moon } = BOARD;
  el("circle", { cx: sun.x, cy: sun.y, r: sun.r }, g);
  for (let k = 0; k < sun.rays; k += 1) {
    const a = (k / sun.rays) * Math.PI * 2;
    el("line", { x1: sun.x + sun.rayIn * Math.cos(a), y1: sun.y + sun.rayIn * Math.sin(a),
                 x2: sun.x + sun.rayOut * Math.cos(a), y2: sun.y + sun.rayOut * Math.sin(a) }, g);
  }
  // Crescent: outer half-circle on the left, inner arc back, so the moon opens right.
  const r = moon.r;
  const ri = moon.r * moon.inner;
  el("path", { d: `M${moon.x} ${moon.y - r} A${r} ${r} 0 1 0 ${moon.x} ${moon.y + r} `
                + `A${ri} ${r} 0 1 1 ${moon.x} ${moon.y - r} Z` }, g);
}

// The wordmark is decoration: drawn in an aria-hidden group and never a planchette target.
function wordmark() {
  const m = BOARD.wordmark;
  const t = el("text", { x: m.x, y: m.y, class: "glyph wordmark" }, svg.querySelector("#wordmark"));
  t.textContent = m.text;
}

function drawGlyphs() {
  const parent = svg.querySelector("#glyphs");
  for (const gl of boardLayout()) {
    const x = gl.x.toFixed(1);
    const y = gl.y.toFixed(1);
    const attrs = { x, y, class: `glyph ${gl.kind}` };
    if (gl.rotate) attrs.transform = `rotate(${gl.rotate.toFixed(2)} ${x} ${y})`;
    const t = el("text", attrs, parent);
    t.textContent = gl.key;
    glyphs.set(gl.key, { x: gl.x, y: gl.y, el: t });
  }
}

function show(label, word, end) {
  if (!strip) return;
  strip.label.textContent = label;
  // One span per word, so a phone wraps between words, never inside one.
  strip.word.replaceChildren(...(word ? word.split("  ") : []).map((w) => {
    const s = document.createElement("span");
    s.textContent = w;
    return s;
  }));
  strip.word.setAttribute("aria-label", word.replace(/ (?! )/g, "").replace(/ +/g, " "));
  strip.end.textContent = end;
}

/** Draw the board into the SVG; strip is {label, word, end}, the message strip's lines. */
export function init(svgEl, stripEls) {
  svg = svgEl;
  strip = stripEls;
  ns = svg.namespaceURI;
  planchette = svg.querySelector("#planchette");
  drawWood();
  ornaments();
  wordmark();
  drawGlyphs();
  // Start at rest with no glide: the markup already puts it there (index.html), and the
  // first move must not animate from the SVG origin.
  planchette.classList.add("snap");
  rest();
  planchette.getBoundingClientRect();
  planchette.classList.remove("snap");
}

/** 1, 2 or 4: every pause and the glide get that much shorter. */
export function setSpeed(s) {
  speed = s;
  if (planchette) planchette.style.transitionDuration = `${GLIDE_MS / s}ms`;
}

function moveTo(x, y) {
  const p = clampToFrame(x, y);
  planchette.style.transform = `translate(${p.x}px, ${p.y}px) scale(${BOARD.planchette.scale})`;
}

// The lit glyph is copied into #lit, drawn after the planchette, so the pointer body can
// never cover it; a fresh copy restarts its short glow (no glow under reduced motion).
function highlight(key) {
  const top = svg.querySelector("#lit");
  top.replaceChildren();
  for (const g of glyphs.values()) g.el.classList.remove("lit");
  if (!key || !glyphs.has(key)) return;
  const g = glyphs.get(key);
  g.el.classList.add("lit");
  const copy = g.el.cloneNode(true);
  copy.classList.add("glow");
  top.appendChild(copy);
}

function point(key) {
  const g = glyphs.get(key);
  if (!g) return;
  moveTo(g.x, g.y);
  highlight(key);
}

/** "FAKED WORKING" -> "F A K E D  W O R K I N G": one space between letters, two between words. */
export function spaced(word) {
  return word.split(" ").map((w) => [...w].join(" ")).join("  ");
}

/** The word the planchette spells for this run ("" if none). */
export function labelFor(run) {
  if (run.dominant_kind && LABELS[run.dominant_kind]) return LABELS[run.dominant_kind];
  if (run.start_possessed) return "ALREADY POSSESSED";
  return "";
}

/** YES (an episode still open), GOODBYE (every episode ended), NO (no episodes). */
export function endingFor(run) {
  const eps = run.episodes || [];
  if (eps.length === 0) return "NO";
  return eps.some((e) => e.end_step === null || e.end_step === undefined) ? "YES" : "GOODBYE";
}

/** What the board and the strip show at the end of the run (also the reduced-motion view). */
export function endState(run) {
  const word = labelFor(run);
  const key = endingFor(run);
  const label = word ? SPELLS
    : key === "NO" ? "The alarm never went on, so the board spells nothing." : "The board spells nothing.";
  return { key, label, word: spaced(word), line: `${key}: ${ENDING_LINES[key]}` };
}

/** Planchette back to the centre, nothing lit, the strip waiting. */
export function rest() {
  token += 1;
  spelling = Promise.resolve();
  if (planchette) moveTo(REST.x, REST.y);
  if (svg) highlight(null);
  show(WAITING, "", "");
}

/** Spell the run's label letter by letter. Resolves when done or cancelled. */
export function spell(run) {
  const mine = (token += 1);
  const word = labelFor(run);
  spelling = (async () => {
    let shown = "";
    for (const ch of word) {
      if (mine !== token) return;
      shown += ch;
      if (ch === " ") {
        await sleep(SPACE_MS / speed);
        continue;
      }
      point(ch);
      show(SPELLS, spaced(shown), "");
      await sleep(LETTER_MS / speed);
    }
  })();
  return spelling;
}

/** The end of playback: a spelling still running finishes first, then a pause, the ending. */
export async function finish(run) {
  const mine = token;
  await spelling;
  if (mine !== token) return;
  await sleep(ENDING_MS / speed);
  if (mine !== token) return;
  showEnd(run);
}

/** The end state at once: planchette on the ending, the full word and the ending line. */
export function showEnd(run) {
  token += 1;
  const s = endState(run);
  point(s.key);
  show(s.label, s.word, s.line);
}

/**
 * The board for a step without spelling (scrubbing, stepping or paused). Before the alarm:
 * at rest. After it: on the last letter of the label, the whole word in the strip. At the
 * end: the ending.
 */
export function showAt(run, step, atEnd) {
  const word = labelFor(run);
  if (atEnd) {
    showEnd(run);
  } else if (run.flag_step !== null && run.flag_step !== undefined && step >= run.flag_step && word) {
    token += 1;
    point(word.replace(/ /g, "").slice(-1));
    show(SPELLS, spaced(word), "");
  } else {
    rest();
  }
}
