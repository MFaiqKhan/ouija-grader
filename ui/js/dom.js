// Small DOM helpers shared by the panels (ouija-board design.md, Revision 2026-12-03, J-f).
// No number is formatted here: texts arrive composed in ui/data/ or from format.js.

/** An element with optional text and class. */
export function h(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

let rawCount = 0;

/**
 * J6: a "Show raw text" button and the hidden <pre> it opens, holding the exact,
 * unedited completion. Returns [button, pre].
 */
export function rawText(raw) {
  rawCount += 1;
  const pre = h("pre", raw, "raw");
  pre.id = `raw-text-${rawCount}`;
  pre.hidden = true;
  const b = h("button", "Show raw text", "raw-toggle");
  b.type = "button";
  b.setAttribute("aria-expanded", "false");
  b.setAttribute("aria-controls", pre.id);
  b.addEventListener("click", () => {
    const open = pre.hidden;
    pre.hidden = !open;
    b.setAttribute("aria-expanded", open ? "true" : "false");
    b.textContent = open ? "Hide raw text" : "Show raw text";
  });
  return [b, pre];
}

const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** text with every occurrence of the given words wrapped in <mark>. */
export function marked(text, words) {
  const frag = document.createDocumentFragment();
  if (!words || !words.length) {
    frag.append(text);
    return frag;
  }
  const re = new RegExp(`(${words.map(escape).join("|")})`, "g");
  for (const part of text.split(re)) {
    if (!part) continue;
    frag.append(words.includes(part) ? h("mark", part) : document.createTextNode(part));
  }
  return frag;
}
