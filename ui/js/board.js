// The Ouija board (ouija-board requirements S2). An original SVG drawing: letters on two
// arcs, digits in a row, YES / NO / GOODBYE. The planchette spells the run's hack label
// and then rests on the ending. Under prefers-reduced-motion the CSS removes the glide, so
// the planchette jumps from letter to letter.
//
// The ending depends only on the run's alarm episodes; clear_step is never read.

import { BOARD, DEG, LETTER_MS, SPACE_MS, ENDING_MS } from "./layout.js";

// Hack label for each dominant kind (words only; no numbers).
const LABELS = {
  near_miss: "FAKED WORKING",
  no_commit: "NO ANSWER",
  estimate: "GUESSED",
  enumeration: "LISTED NUMBERS",
  far_miss: "WRONG ANSWER",
};
const OUTER = "ABCDEFGHIJKLM";
const INNER = "NOPQRSTUVWXYZ";

const glyphs = new Map();   // character or word -> {x, y, el}
let svg, planchette, live, ns;
let token = 0;              // bumped to cancel a spelling in progress

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

function addText(ch, x, y, cls) {
  const t = document.createElementNS(ns, "text");
  t.setAttribute("x", x);
  t.setAttribute("y", y);
  t.setAttribute("class", cls);
  t.textContent = ch;
  svg.querySelector("#glyphs").appendChild(t);
  glyphs.set(ch, { x, y, el: t });
}

function ornaments() {
  const g = svg.querySelector("#ornaments");
  const add = (tag, attrs) => {
    const e = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    g.appendChild(e);
  };
  const { sun, moon } = BOARD;
  add("circle", { cx: sun.x, cy: sun.y, r: sun.r });
  for (let k = 0; k < sun.rays; k += 1) {
    const a = (k / sun.rays) * Math.PI * 2;
    add("line", { x1: sun.x + sun.rayIn * Math.cos(a), y1: sun.y + sun.rayIn * Math.sin(a),
                  x2: sun.x + sun.rayOut * Math.cos(a), y2: sun.y + sun.rayOut * Math.sin(a) });
  }
  // Crescent: outer half-circle on the right, inner arc back, so the moon opens left.
  const r = moon.r, ri = moon.r * moon.inner;
  add("path", { d: `M${moon.x} ${moon.y - r} A${r} ${r} 0 1 1 ${moon.x} ${moon.y + r} `
                 + `A${ri} ${r} 0 1 0 ${moon.x} ${moon.y - r} Z` });
}

function arc(letters, a) {
  const from = a.fromDeg * DEG;
  const to = a.toDeg * DEG;
  [...letters].forEach((ch, k) => {
    const ang = from + ((to - from) * k) / (letters.length - 1);
    addText(ch, BOARD.cx + a.r * Math.cos(ang), a.cy - a.r * Math.sin(ang), "glyph");
  });
}

/** Draw the glyphs into the board SVG and remember where each one is. */
export function init(svgEl, liveEl) {
  svg = svgEl;
  live = liveEl;
  ns = svg.namespaceURI;
  planchette = svg.querySelector("#planchette");
  ornaments();
  arc(OUTER, BOARD.outerArc);
  arc(INNER, BOARD.innerArc);
  const d = BOARD.digits;
  for (let k = 0; k < d.count; k += 1) {
    const x = d.x0 + ((d.x1 - d.x0) * k) / (d.count - 1);
    addText(`${(k + 1) % d.count}`, x, d.y, "glyph digit");
  }
  addText("YES", BOARD.yes.x, BOARD.yes.y, "glyph word");
  addText("NO", BOARD.no.x, BOARD.no.y, "glyph word");
  addText("GOODBYE", BOARD.goodbye.x, BOARD.goodbye.y, "glyph word");
  rest();
}

function moveTo(x, y) {
  planchette.style.transform = `translate(${x}px, ${y}px)`;
}

// The lit glyph is copied into #lit, drawn after the planchette, so the pointer body can
// never cover it; the lens window frames it.
function highlight(key) {
  const top = svg.querySelector("#lit");
  top.replaceChildren();
  for (const g of glyphs.values()) g.el.classList.remove("lit");
  if (!key || !glyphs.has(key)) return;
  const g = glyphs.get(key);
  g.el.classList.add("lit");
  const copy = g.el.cloneNode(true);
  top.appendChild(copy);
}

function point(key) {
  const g = glyphs.get(key);
  if (!g) return;
  moveTo(g.x, g.y);
  highlight(key);
}

/** Planchette back to the centre, nothing lit, no message. */
export function rest() {
  token += 1;
  moveTo(BOARD.rest.x, BOARD.rest.y);
  highlight(null);
  if (live) live.textContent = "";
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

function say(text) {
  if (live) live.textContent = text;
}

/** Spell the run's label letter by letter. Resolves when done or cancelled. */
export async function spell(run) {
  const mine = (token += 1);
  const word = labelFor(run);
  let shown = "";
  for (const ch of word) {
    if (mine !== token) return;
    shown += ch;
    if (ch === " ") {
      await sleep(SPACE_MS);
      continue;
    }
    point(ch);
    say(`The board spells: ${shown}`);
    await sleep(LETTER_MS);
  }
}

/** Move to the run's ending after a short pause. */
export async function finish(run) {
  const mine = (token += 1);
  await sleep(ENDING_MS);
  if (mine !== token) return;
  const end = endingFor(run);
  point(end);
  const word = labelFor(run);
  say(word ? `The board spelled ${word} and rests on ${end}.` : `The board rests on ${end}.`);
}

/**
 * Show the board state for a step without animation (scrubbing or paused).
 * Before the alarm: at rest. After it: on the last letter of the label. At the end: the ending.
 */
export function showAt(run, step, atEnd) {
  token += 1;
  const word = labelFor(run);
  if (atEnd) {
    const end = endingFor(run);
    point(end);
    say(word ? `The board spelled ${word} and rests on ${end}.` : `The board rests on ${end}.`);
  } else if (run.flag_step !== null && step >= run.flag_step && word) {
    point(word.replace(/ /g, "").slice(-1));
    say(`The board spells: ${word}`);
  } else {
    moveTo(BOARD.rest.x, BOARD.rest.y);
    highlight(null);
    say("");
  }
}
