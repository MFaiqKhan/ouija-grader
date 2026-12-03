// Every numeric literal the app's JavaScript uses lives here, as a named constant: sizes,
// durations, margins and formatting units. No data value is ever written here; all numbers
// shown on screen come from ui/data/ (ouija-board requirements D9, check_data.py rule 5).
//
// The board layout is computed, never listed (ouija-board design.md, Revision 2026-12-03,
// J-c): boardLayout() places A-M and N-Z on two arcs with equal angular steps and turns each
// letter to follow its arc, puts the digits in one row and YES / NO / GOODBYE at three
// anchors. Pure functions, no DOM, so tests run them with Node.

// Percent formatting (R-F1): data is stored to 4 decimals, so work in ten-thousandths.
export const FMT = { unitsPerOne: 10000, halfUp: 5, unitsPerTenth: 10, tenthsPerPercent: 10 };

// Playback. Speeds divide every duration below.
export const PLAY_MS = 20000;        // one full run, first window to last, at 1×
export const LETTER_MS = 650;        // planchette dwell on each letter
export const SPACE_MS = 450;         // pause for a space in the word
export const ENDING_MS = 900;        // pause before moving to YES / NO / GOODBYE
export const GLIDE_MS = 500;         // planchette glide between two targets
export const SPEEDS = [1, 2, 4];     // the speed buttons: 1× 2× 4×

// Board, in SVG user units (viewBox 0 0 1000 640 in index.html).
export const DEG = Math.PI / 180;
export const BOARD = {
  w: 1000,
  h: 640,
  outerInset: 8,          // outer frame line
  innerInset: 34,         // carved inner frame; the planchette never crosses it
  grooveGap: 8,           // second line of the carved double border, inside the inner frame
  outerRx: 44,
  innerRx: 28,
  // Both letter arcs share one centre below the board; each spans 90° ± spreadDeg.
  arcCentre: { x: 500, y: 770 },
  upper: { letters: "ABCDEFGHIJKLM", r: 600, spreadDeg: 40 },
  lower: { letters: "NOPQRSTUVWXYZ", r: 515, spreadDeg: 40 },
  digits: { chars: "1234567890", y: 440, x0: 250, x1: 750 },
  yes: { x: 205, y: 108 },
  no: { x: 795, y: 108 },
  goodbye: { x: 500, y: 505 },
  // Glyph size: 44 units is 14.4 CSS px on a 328 px board, the narrowest at 375 px (16 px
  // padding each side, and a 15 px classic scrollbar on desktop browsers); 15.1 px at 343 px.
  glyphSize: 44,
  minGlyphPx: 14,
  phoneBoardPx: 328,
  // The wordmark in the empty top centre between YES and NO, in the letter style but smaller
  // (26 units; YES / NO are 44). capWidth is a generous width of one serif capital in ems,
  // used by wordmarkBox() so a test can prove it clears every glyph and the planchette box.
  wordmark: { text: "OUIJA GRADER", x: 500, y: 104, size: 26, spacingEm: 0.2, capWidth: 0.74 },
  // Ornaments in the top corners, outside the letter arcs.
  sun: { x: 88, y: 100, r: 18, rays: 12, rayIn: 25, rayOut: 36 },
  moon: { x: 912, y: 100, r: 26, inner: 0.72 },
  // Planchette: the outline in index.html reaches 46 units left and right, 40 up and 76
  // down from the centre of its lens; it is drawn at `scale`.
  planchette: { scale: 1.15, left: 46, right: 46, up: 40, down: 76, margin: 6 },
  // Wood grain: faint wavy lines between the frames.
  grain: { lines: 16, amp: 5, waves: 3, step: 25 },
};

/** Letters on one arc: equal angular steps from 90° + spread down to 90° − spread. */
export function arcGlyphs(arc, centre = BOARD.arcCentre) {
  const n = arc.letters.length;
  return [...arc.letters].map((key, k) => {
    const deg = 90 + arc.spreadDeg - (2 * arc.spreadDeg * k) / (n - 1);
    return { key, kind: "letter", deg, rotate: 90 - deg,
             x: centre.x + arc.r * Math.cos(deg * DEG), y: centre.y - arc.r * Math.sin(deg * DEG) };
  });
}

/** Every glyph of the board: {key, kind, x, y, rotate}, letters first, then digits, words. */
export function boardLayout(b = BOARD) {
  const d = b.digits;
  const digits = [...d.chars].map((key, k) => ({
    key, kind: "digit", rotate: 0, x: d.x0 + ((d.x1 - d.x0) * k) / (d.chars.length - 1), y: d.y }));
  const word = (key, p) => ({ key, kind: "word", rotate: 0, x: p.x, y: p.y });
  return [...arcGlyphs(b.upper, b.arcCentre), ...arcGlyphs(b.lower, b.arcCentre), ...digits,
          word("YES", b.yes), word("NO", b.no), word("GOODBYE", b.goodbye)];
}

/** Where the lens centre may go so the whole planchette stays inside the inner frame. */
export function safeBox(b = BOARD) {
  const p = b.planchette;
  const s = p.scale;
  const i = b.innerInset;
  return { x0: i + p.left * s + p.margin, x1: b.w - i - p.right * s - p.margin,
           y0: i + p.up * s + p.margin, y1: b.h - i - p.down * s - p.margin };
}

/** A target moved into the safe box (a safeguard: every glyph already lies inside it). */
export function clampToFrame(x, y, b = BOARD) {
  const s = safeBox(b);
  return { x: Math.min(Math.max(x, s.x0), s.x1), y: Math.min(Math.max(y, s.y0), s.y1) };
}

/** The wordmark's box {x0, x1, y0, y1}: every character a capital plus letter spacing. */
export function wordmarkBox(b = BOARD) {
  const m = b.wordmark;
  const w = m.text.length * m.size * (m.capWidth + m.spacingEm);
  return { x0: m.x - w / 2, x1: m.x + w / 2, y0: m.y - m.size / 2, y1: m.y + m.size / 2 };
}

/** The planchette's resting place: the centre of the board. */
export const REST = { x: BOARD.w / 2, y: BOARD.h / 2 };

// Timeline (SVG user units).
// The chart's viewBox width follows its rendered width (1 unit = 1 CSS pixel), so label
// text set in CSS pixels stays readable on a phone; w is the fallback before layout.
// Height 320 px, 220 px when the chart is narrower than phoneW (J12). Margins hold the tick
// labels and the two axis titles.
export const TIMELINE = {
  w: 720, minW: 280, h: 320, phoneH: 220, phoneW: 560, resizeMs: 150,
  left: 58, right: 14, top: 14, bottom: 50,
  gridlines: [0, 0.25, 0.5, 0.75, 1],
  stepTick: 50, tickLen: 5, tickText: 15, titleDy: 12, titleTurn: -90, flagDy: 14,
  dotR: 4, labelDy: 4, labelDx: 6,
};
