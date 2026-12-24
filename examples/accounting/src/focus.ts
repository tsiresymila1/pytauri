// A search result to show: the list opens on its page, then its row is highlighted.
let pending: number | null = null;

/** The page of the pending row (first page when there is none). */
export const focusPage = (size: number) => (pending === null ? 0 : Math.floor(pending / size));

/** Opens the next list on `position`, then highlights the row showing `title` (and `date`). */
export function focusRow(position: number, title: string, date: string) {
  pending = position;
  const squash = (s: string) => s.replace(/\s+/g, "");
  const until = Date.now() + 3000;
  const look = () => {
    const rows = [...document.querySelectorAll("main tbody tr, main article.entry")]
      .filter((r) => squash(r.textContent ?? "").includes(squash(title)));
    // several rows can share a title (entry labels): the one with the date wins
    const row = rows.find((r) => r.textContent?.includes(date)) ?? rows[0];
    if (row) {
      pending = null;
      row.scrollIntoView({ block: "center" });
      row.classList.add("found");
      setTimeout(() => row.classList.remove("found"), 2500);
    } else if (Date.now() < until) {
      setTimeout(look, 100); // the list is still loading
    } else {
      pending = null;
    }
  };
  setTimeout(look, 50);
}
