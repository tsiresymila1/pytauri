// As one types: "/" for the skills of the agent, "@" for the elements of the building.
import { byId, h } from "../ui/dom";

export type Choice = { name: string; about?: string; insert: string };
export type Source = { mark: string; choices(word: string): Choice[] };

const MOST = 40;

export class Completion {
  private readonly list = byId("chat-choices");
  private readonly text: HTMLTextAreaElement;
  private readonly sources: Source[];
  private shown: Choice[] = [];
  private at = 0;
  /** Where the word begins. */
  private from = 0;

  constructor(text: HTMLTextAreaElement, sources: Source[]) {
    this.text = text;
    this.sources = sources;
    text.addEventListener("input", () => this.update());
    text.addEventListener("click", () => this.update());
    text.addEventListener("blur", () => this.close());
  }

  /** Whether the key was for the list. */
  key(e: KeyboardEvent): boolean {
    if (this.list.hidden || e.isComposing) return false;
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (step) this.point((this.at + step + this.shown.length) % this.shown.length);
    else if (e.key === "Enter" || e.key === "Tab") this.take(this.shown[this.at]);
    else if (e.key === "Escape") this.close();
    else return false;
    e.preventDefault();
    e.stopPropagation(); // Escape would also let go of what is selected
    return true;
  }

  /** From a button: as if the mark was typed. */
  start(mark: string) {
    const { value, selectionStart: at } = this.text;
    const space = at && !/\s/.test(value[at - 1]) ? " " : "";
    this.text.setRangeText(space + mark, at, at, "end");
    this.text.focus();
    this.update();
  }

  private update() {
    const before = this.text.value.slice(0, this.text.selectionStart);
    for (const { mark, choices } of this.sources) {
      const start = before.lastIndexOf(mark);
      const alone = start === 0 || /\s/.test(before[start - 1] ?? "");
      const word = before.slice(start + 1);
      if (start < 0 || !alone || /\n/.test(word) || (mark === "/" && /\s/.test(word))) continue;
      this.shown = choices(word.toLowerCase()).slice(0, MOST);
      if (!this.shown.length) continue;
      this.from = start;
      return this.show();
    }
    this.close();
  }

  private show() {
    this.list.replaceChildren(
      ...this.shown.map((choice, i) => {
        const row = h(
          "div",
          { role: "option", id: `choice-${i}`, title: choice.about ?? "" },
          h("strong", {}, choice.name),
          h("span", {}, choice.about ?? ""),
        );
        row.onmousedown = (e) => {
          e.preventDefault(); // the text keeps the focus
          this.take(choice);
        };
        return row;
      }),
    );
    this.list.hidden = false;
    this.text.ariaExpanded = "true";
    this.point(0);
  }

  private point(at: number) {
    this.at = at;
    [...this.list.children].forEach((row, i) => (row.ariaSelected = String(i === at)));
    this.list.children[at].scrollIntoView({ block: "nearest" });
    this.text.setAttribute("aria-activedescendant", `choice-${at}`);
  }

  private take({ insert }: Choice) {
    this.text.setRangeText(`${insert} `, this.from, this.text.selectionStart, "end");
    this.close();
    this.text.dispatchEvent(new Event("input"));
  }

  private close() {
    this.list.hidden = true;
    this.text.ariaExpanded = "false";
    this.text.removeAttribute("aria-activedescendant");
  }
}
