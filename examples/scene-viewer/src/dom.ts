export const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

/** The line at the bottom of the panel. */
export const status = (text: string) => void (byId("status").textContent = text);
