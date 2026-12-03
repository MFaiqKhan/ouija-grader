// The top bar's Sections button on phones (ouija-board design.md, Revision 2026-12-03,
// J3, J-f). A button toggles the anchor list through aria-expanded (the CSS shows the list
// when it is "true"); following a link or pressing Escape folds it again. No <details>.

/** Wire the toggle. doc is the document (passed in so a test can use a stand-in). */
export function initNav(button, list, doc) {
  const isOpen = () => button.getAttribute("aria-expanded") === "true";
  const set = (open) => button.setAttribute("aria-expanded", open ? "true" : "false");
  button.addEventListener("click", () => set(!isOpen()));
  list.addEventListener("click", (e) => {
    if (e.target && e.target.closest && e.target.closest("a")) set(false);
  });
  doc.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && isOpen()) {
      set(false);
      button.focus();
    }
  });
}
