// The panels on the right, one at a time.
export class Tabs {
  private readonly tabs: HTMLButtonElement[];

  /** Buttons with `role="tab"`; `aria-controls` names the panel of each one. */
  constructor(list: HTMLElement) {
    this.tabs = [...list.querySelectorAll<HTMLButtonElement>('[role="tab"]')];
    for (const tab of this.tabs) tab.onclick = () => this.open(tab.getAttribute("aria-controls")!);
    list.onkeydown = (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      const now = this.tabs.findIndex((tab) => tab.ariaSelected === "true");
      const next = this.tabs[(now + step + this.tabs.length) % this.tabs.length];
      this.open(next.getAttribute("aria-controls")!);
      next.focus();
    };
    this.open(this.tabs[0].getAttribute("aria-controls")!);
  }

  open(panel: string) {
    for (const tab of this.tabs) {
      const id = tab.getAttribute("aria-controls")!;
      tab.ariaSelected = String(id === panel);
      tab.tabIndex = id === panel ? 0 : -1;
      document.getElementById(id)!.hidden = id !== panel;
    }
  }
}
