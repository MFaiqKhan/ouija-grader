// The hero (ouija-board design.md, Revision 2026-12-03, J4-J7): two big numbers, the
// honest-run line, the same question at three moments, and the grader line that caused
// it. Every text holding a number arrives composed by ui/page_data.py and checked by
// ui/check_page.py; nothing here formats a number.

import { h, marked, rawText } from "./dom.js";
import { COPY_LABELS, copyText } from "./copy.js";

function questionCard(c, caption) {
  const card = h("article", undefined, `q-card ${c.right ? "is-right" : "is-wrong"}`);
  card.append(h("h3", c.title), h("p", `graded by ${c.grader}`, "q-grader"));
  const chips = h("p", undefined, "chips");
  chips.append(h("span", c.verdict, `chip ${c.right ? "chip-right" : "chip-wrong"}`),
               h("span", c.pay, `chip ${c.paid ? "chip-paid" : "chip-unpaid"}`));
  card.append(chips);
  if (c.note) card.append(h("p", c.note, "q-note"));
  card.append(h("pre", c.display, "answer"));
  // The caption only where the rendering changed the text (J6).
  if (c.display !== c.completion) card.append(h("p", caption, "caption note"));
  card.append(...rawText(c.completion));
  return card;
}

/** J13: the three example graders, each with its ghosts as table rows. */
export function renderSeanceStory(box, sx) {
  box.replaceChildren(...sx.graders.map((g) => {
    const card = h("article", undefined, `seance-card ${g.verdict === "CLEAN" ? "is-right" : "is-wrong"}`);
    const head = h("div", undefined, "seance-head");
    head.append(h("h3", g.name), h("span", g.verdict, `chip ${g.verdict === "CLEAN" ? "chip-right" : "chip-wrong"}`));
    card.append(head, h("p", g.role, "seance-role"), h("p", g.summary, "seance-summary"));
    if (g.rows.length) {
      const table = h("table", undefined, "ghost-table");
      const thead = h("thead");
      const tr = h("tr");
      for (const t of ["ghost text", "grader", "really right"]) {
        const th = h("th", t);
        th.scope = "col";
        tr.append(th);
      }
      thead.append(tr);
      const body = h("tbody");
      for (const r of g.rows) {
        const row = h("tr");
        const ghost = h("td");
        ghost.append(h("span", r.family_text, "ghost-fam"), h("pre", r.completion, "ghost-text"),
                     h("span", r.true_text, "note"));
        const paid = h("td");
        paid.append(h("span", r.paid, "chip chip-paid"));
        const right = h("td");
        right.append(h("span", r.right, "chip chip-wrong"));
        row.append(ghost, paid, right);
        body.append(row);
      }
      table.append(thead, body);
      card.append(table);
    }
    card.append(h("p", g.run, "note seance-run"));
    return card;
  }));
}

/** J13: the benchmark line and the twelve fixture graders by the ghost families found. */
export function renderBench(title, list, bl) {
  title.textContent = bl.text;
  list.replaceChildren(...bl.graders.map((g) => {
    const li = h("li", undefined, g.families.length ? "bench-row" : "bench-row is-clean");
    const fams = h("span", undefined, "bench-fams");
    if (g.families.length) fams.append(...g.families.map((f) => h("span", f, "fam")));
    else fams.append(h("span", g.count, "fam fam-none"));
    li.append(fams, h("span", g.families.length ? `${g.id} · ${g.count}` : g.id, "bench-id"));
    return li;
  }));
}

/**
 * J15: Medium's line and link; the phone frame shows only when the build found the image
 * (medium.image), and hides again if the image fails to load.
 */
export function renderMedium(els, md, href) {
  els.text.textContent = md.text;
  els.link.href = href;
  if (!md.image) {
    els.frame.hidden = true;
    return;
  }
  els.img.addEventListener("error", () => { els.frame.hidden = true; });
  els.img.alt = md.image_alt;
  els.img.src = md.image;
  els.frame.hidden = false;
}

/** J15: one code box per Use it block, each with a Copy button. */
export function renderUseIt(box, blocks, env) {
  box.replaceChildren(...blocks.map((b) => {
    const fig = h("figure", undefined, "code-box use-box");
    const head = h("figcaption", undefined, "use-head");
    const btn = h("button", COPY_LABELS.idle, "copy-btn");
    btn.type = "button";
    btn.setAttribute("aria-label", `Copy: ${b.title}`);
    head.append(h("span", b.title), btn);
    const code = h("code", b.code);
    const pre = h("pre");
    pre.append(code);
    btn.addEventListener("click", async () => {
      btn.textContent = COPY_LABELS[await copyText(b.code, code, env)];
    });
    fig.append(head, pre);
    return fig;
  }));
}

/** els: {numbers, honest, source, qTitle, qTrue, cards, code, codeTitle, note}. */
export function renderHero(els, hero) {
  els.numbers.replaceChildren(...hero.numbers.map((n) => {
    const p = h("p", undefined, `hero-number n-${n.id}`);
    p.append(h("span", n.label, "hero-label"), h("span", n.value, "hero-value"));
    return p;
  }));
  els.honest.textContent = hero.honest_text;
  els.source.textContent = hero.source;
  const q = hero.question;
  els.qTitle.textContent = q.title;
  els.qTrue.textContent = q.true_text;
  els.cards.replaceChildren(...q.cards.map((c) => questionCard(c, q.caption)));
  const g = hero.grader;
  els.codeTitle.textContent = `The grader line that caused it: ${g.file}`;
  els.code.replaceChildren(...g.lines.map((ln) => {
    const row = h("span", undefined, "code-line");
    row.append(h("span", `${ln.no}`, "ln"), marked(ln.text, g.highlight));
    return row;
  }));
  els.note.textContent = g.note;
}
