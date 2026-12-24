export const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

/** 92867 → "1:32.86" */
export function clock(ms: number) {
  const seconds = (Math.floor(ms / 10) / 100) % 60;
  return `${Math.floor(ms / 60000)}:${seconds.toFixed(2).padStart(5, "0")}`;
}
