// The keys. Escape leaves one thing at a time, the last one that was entered first.
type Actions = Record<string, () => unknown>;
type Mode = { readonly on: boolean; set(on: boolean): unknown };

export function listenToKeys(actions: Actions, modes: Mode[], otherwise: () => void) {
  addEventListener("keydown", (e) => {
    const field = e.target instanceof HTMLElement && e.target.matches("input, select");
    if (field || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
    if (e.key === "Escape") {
      const mode = modes.find((m) => m.on);
      if (mode) mode.set(false);
      else otherwise();
    } else actions[e.key.toLowerCase()]?.();
  });
}
