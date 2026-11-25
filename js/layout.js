// Every numeric literal the app's JavaScript uses lives here, as a named constant: sizes,
// durations, margins and formatting units. No data value is ever written here; all numbers
// shown on screen come from ui/data/ (ouija-board requirements D9, check_data.py rule 5).

// Percent formatting (R-F1): data is stored to 4 decimals, so work in ten-thousandths.
export const FMT = { unitsPerOne: 10000, halfUp: 5, unitsPerTenth: 10, tenthsPerPercent: 10 };

// Playback.
export const PLAY_MS = 20000;        // one full run, first window to last
export const LETTER_MS = 650;        // planchette dwell on each letter
export const SPACE_MS = 450;         // pause for a space in the word
export const ENDING_MS = 900;        // pause before moving to YES / NO / GOODBYE

// Board (SVG user units; viewBox in index.html is 0 0 600 380).
export const DEG = Math.PI / 180;
export const BOARD = {
  cx: 300,
  // Values measured in Chrome (owner, 2026-11-25): no glyph boxes overlap, within each arc
  // or between the two, and all glyphs sit inside the frame (glyph font 26px, board.css).
  outerArc: { cy: 300, r: 255, fromDeg: 162, toDeg: 18 },   // A-M
  innerArc: { cy: 300, r: 182, fromDeg: 160, toDeg: 20 },   // N-Z
  digits: { count: 10, y: 298, x0: 165, x1: 435 },            // 1 2 ... 9 0
  yes: { x: 70, y: 52 },
  no: { x: 530, y: 52 },
  goodbye: { x: 300, y: 352 },
  rest: { x: 300, y: 205 },
  // Ornaments in the free corners below YES and NO, clear of the letter arcs.
  sun: { x: 46, y: 112, r: 16, rays: 8, rayIn: 21, rayOut: 28 },
  moon: { x: 536, y: 112, r: 18, inner: 0.78 },
  // The lit glyph is redrawn above the planchette so the pointer never hides it.
};

// Timeline (SVG user units).
// The chart's viewBox width follows its rendered width (1 unit = 1 CSS pixel), so label
// text set in CSS pixels stays readable on a phone; w is the fallback before layout.
export const TIMELINE = {
  w: 720, minW: 280, h: 260, compactH: 150, resizeMs: 150,
  left: 44, right: 12, top: 12, bottom: 26,
  gridlines: [0, 0.25, 0.5, 0.75, 1],
  dotR: 4, labelDy: 4, labelDx: 6,
};
