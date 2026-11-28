// Whether the default run plays by itself on first load (ouija-board design.md, Revision
// 2026-11-28 (demo page), P5). Kept apart from main.js, which needs the DOM, so a test can
// run it with Node. Autoplay is skipped when the reader asked for reduced motion.

export const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";

/** matchMedia is window.matchMedia (or a stand-in); without it, autoplay is allowed. */
export function shouldAutoplay(matchMedia) {
  if (typeof matchMedia !== "function") return true;
  return !matchMedia(REDUCED_MOTION).matches;
}
