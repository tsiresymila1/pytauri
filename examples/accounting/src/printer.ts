// The printer of this computer: kept in localStorage, like the theme. Empty = the system default.
import { api } from "./api";

const KEY = "accounting.printer";
export const getPrinter = (): string | null => localStorage.getItem(KEY) || null;
export const setPrinter = (name: string | null) => (name ? localStorage.setItem(KEY, name) : localStorage.removeItem(KEY));

/** Make the PDF, then send it straight to the printer: no file manager, no print window. */
export async function printDocument(makePdf: () => Promise<string>): Promise<void> {
  const path = await makePdf();
  await api.printFile(path, getPrinter());
}
