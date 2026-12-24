// The panels on the right, one at a time. The rail opens them, and closes the open one.
export class Tabs {
  private readonly tabs: HTMLButtonElement[];
  private readonly panel: HTMLElement;
  /** Called with the name of the panel, or `null` when it closes. */
  onChange = (_: string | null) => {};

  /** Buttons with `role="tab"`; `aria-controls` names the section of each one. */
  constructor(list: HTMLElement, panel: HTMLElement) {
    this.panel = panel;
    this.tabs = [...list.querySelectorAll<HTMLButtonElement>('[role="tab"]')];
    for (const tab of this.tabs)
      tab.onclick = () => (tab.ariaSelected === "true" ? this.close() : this.open(nameOf(tab)));
    list.onkeydown = (e) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      const now = this.tabs.indexOf(document.activeElement as HTMLButtonElement);
      const next = this.tabs[(now + step + this.tabs.length) % this.tabs.length];
      this.open(nameOf(next));
      next.focus();
    };
    this.open(nameOf(this.tabs[0]));
  }

  get current() {
    const tab = this.tabs.find((t) => t.ariaSelected === "true");
    return tab ? nameOf(tab) : null;
  }

  open(name: string) {
    this.show(name);
  }

  close() {
    this.show(null);
  }

  private show(name: string | null) {
    if (name && name === this.current) return;
    this.panel.hidden = name === null;
    for (const tab of this.tabs) {
      const own = nameOf(tab);
      tab.ariaSelected = String(own === name);
      tab.tabIndex = own === (name ?? nameOf(this.tabs[0])) ? 0 : -1;
      document.getElementById(own)!.hidden = own !== name;
    }
    this.onChange(name);
  }
}

const nameOf = (tab: HTMLElement) => tab.getAttribute("aria-controls")!;
