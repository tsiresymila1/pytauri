// Display preferences of this computer, kept in localStorage (like the theme).
const PAGE_KEY = "accounting.pageSize";
export const PAGE_SIZES = [10, 25, 50, 100] as const;

/** Rows per page in every list. */
export const getPageSize = (): number => {
  const n = Number(localStorage.getItem(PAGE_KEY));
  return (PAGE_SIZES as readonly number[]).includes(n) ? n : 25;
};
export const setPageSize = (n: number) => localStorage.setItem(PAGE_KEY, String(n));
