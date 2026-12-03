// Whether the default run plays by itself on first load (ouija-board design.md, Revision
// 2026-11-28 (demo page), P5). Kept apart from main.js, which needs the DOM, so a test can
// run it with Node. Autoplay is skipped when the reader asked for reduced motion.

export const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";

/** matchMedia is window.matchMedia (or a stand-in); without it, autoplay is allowed. */
/** True when the reader asked for reduced motion: the board then shows its end state at
 *  once and the planchette never glides (Revision 2026-12-03, J10). */
export function reducedMotion(matchMedia) {
  return !shouldAutoplay(matchMedia);
}

export function shouldAutoplay(matchMedia) {
  if (typeof matchMedia !== "function") return true;
  return !matchMedia(REDUCED_MOTION).matches;
}
