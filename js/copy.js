// Copy buttons for the Use it code boxes (ouija-board design.md, Revision 2026-12-03, J15,
// J-f). With the clipboard API the text is copied; without it (or when it refuses, for
// example on plain http), the code is selected so the reader can press Ctrl+C or Cmd+C.
// env is {navigator, document, window}, passed in so a test can run this with stand-ins.

/** Select every character of el; returns true when a selection was made. */
export function selectText(el, env) {
  const sel = env.window.getSelection ? env.window.getSelection() : null;
  if (!sel || !env.document.createRange) return false;
  const range = env.document.createRange();
  range.selectNodeContents(el);
  sel.removeAllRanges();
  sel.addRange(range);
  return true;
}

/** Copy text, or select el as the fallback. Resolves to "copied" or "selected". */
export async function copyText(text, el, env) {
  const clip = env.navigator && env.navigator.clipboard;
  if (clip && typeof clip.writeText === "function") {
    try {
      await clip.writeText(text);
      return "copied";
    } catch {
      // fall through to selecting the text
    }
  }
  selectText(el, env);
  return "selected";
}

/** The button's label after a click. */
export const COPY_LABELS = { idle: "Copy", copied: "Copied", selected: "Selected: press Ctrl+C" };
