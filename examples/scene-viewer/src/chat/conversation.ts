// What was said, and how it is shown. The entries are plain values: they can be kept.
import type { Attached } from "./files";
import { h } from "../ui/dom";
import { icon } from "../ui/icons";
import { copyText, markdown } from "../ui/markdown";
import { chipOf } from "./files";
import { enlarge } from "./lightbox";
import { filmOf } from "./film";
import { subjectOf, wordsOf } from "./tools";

export type Said = {
  kind: "session" | "begin" | "text" | "think" | "tool" | "done" | "notice" | "error";
  text: string;
  id: string;
  arguments: Record<string, unknown> | null;
  images: string[];
  failed: boolean;
};

type Tool = {
  kind: "tool";
  id: string;
  name: string;
  given: Record<string, unknown> | null;
  text: string;
  images: string[];
  state: "busy" | "done" | "failed" | "stopped";
};
export type Entry =
  | { kind: "mine"; text: string; files: Attached[] }
  | { kind: "theirs" | "think" | "error"; text: string }
  | Tool;

const FILMS = ["film_visit", "save_film", "record"]; // tools that make one, at `path`
const NEAR = 60; // pixels from the end: then the view follows

export class Conversation {
  entries: Entry[] = [];
  private readonly place: HTMLElement;
  private readonly nodes = new Map<Entry, HTMLElement>();
  private readonly changed = new Set<Entry>();
  /** Made once: a film that plays goes on when its row is drawn again. */
  private readonly films = new Map<string, HTMLElement>();
  private readonly notice = h("p", { className: "notice", role: "status" });
  private follows = true;
  private frame = 0;
  /** The end is, or is not, on the screen. */
  onFollow = (_follows: boolean) => {};

  constructor(place: HTMLElement) {
    this.place = place;
    place.onscroll = () => {
      this.follows = place.scrollHeight - place.scrollTop - place.clientHeight < NEAR;
      this.onFollow(this.follows);
    };
  }

  /** Another one, or an empty one. */
  open(entries: Entry[]) {
    this.entries = [];
    this.nodes.clear();
    this.films.clear();
    this.changed.clear();
    this.place.replaceChildren();
    for (const entry of entries) this.add(entry);
    this.toEnd();
  }

  say(text: string, files: Attached[]) {
    this.add({ kind: "mine", text, files });
    this.toEnd();
  }

  hear({ kind, text, id, arguments: given, images, failed }: Said) {
    if (kind !== "notice") this.notice.remove();
    const last = this.entries.at(-1);
    if (kind === "text" && last?.kind === "theirs") this.more(last, text);
    else if (kind === "begin" || kind === "text") this.add({ kind: "theirs", text });
    else if (kind === "think")
      if (last?.kind === "think") this.more(last, text);
      else this.add({ kind: "think", text });
    else if (kind === "error") this.fail(text);
    else if (kind === "notice") {
      this.notice.textContent = `Trying again: ${text}`;
      this.place.append(this.notice);
    } else if (kind === "tool") {
      const known = this.tool(id);
      if (known) {
        known.given = given ?? known.given;
        this.touch(known);
      } else this.add({ kind: "tool", id, name: text, given, text: "", images: [], state: "busy" });
    } else if (kind === "done") {
      const tool = this.tool(id);
      if (!tool) return;
      Object.assign(tool, { text, images, state: failed ? "failed" : "done" });
      this.touch(tool);
    }
  }

  fail(text: string) {
    this.add({ kind: "error", text: text || "It did not work." });
  }

  /** The turn is over: nothing is going on any more. */
  end() {
    this.notice.remove();
    for (const entry of this.entries)
      if (entry.kind === "tool" && entry.state === "busy") {
        entry.state = "stopped";
        this.touch(entry);
      }
    this.draw();
  }

  toEnd() {
    this.follows = true;
    this.draw();
  }

  private tool(id: string) {
    return this.entries.findLast((e): e is Tool => e.kind === "tool" && e.id === id);
  }

  private more(entry: Entry & { text: string }, text: string) {
    entry.text += text;
    this.touch(entry);
  }

  private add(entry: Entry) {
    this.entries.push(entry);
    this.touch(entry);
  }

  /** Drawn at the next frame: a hundred words may come before it. */
  private touch(entry: Entry) {
    this.changed.add(entry);
    // a timer: frames stop when the window is covered
    this.frame ||= window.setTimeout(() => this.draw(), 30);
  }

  private draw() {
    clearTimeout(this.frame);
    this.frame = 0;
    for (const entry of this.changed) {
      const old = this.nodes.get(entry);
      const node = this.nodeOf(entry);
      if (old instanceof HTMLDetailsElement && node instanceof HTMLDetailsElement)
        node.open = old.open;
      this.nodes.set(entry, node);
      if (old) old.replaceWith(node);
      else this.place.append(node);
    }
    this.changed.clear();
    if (this.follows) this.place.scrollTop = this.place.scrollHeight;
  }

  private nodeOf(entry: Entry): HTMLElement {
    switch (entry.kind) {
      case "mine": {
        const files = h("div", { className: "files" }, ...entry.files.map(chipOf));
        const bubble = h("p", {}, entry.text);
        return h(
          "article",
          { className: "mine" },
          ...(entry.files.length ? [files] : []),
          ...(entry.text ? [bubble] : []),
        );
      }
      case "theirs":
        return this.theirs(entry.text);
      case "think":
        return h(
          "details",
          { className: "think" },
          h("summary", {}, "Thinking"),
          h("p", {}, entry.text),
        );
      case "error":
        return h("p", { className: "wrong", role: "alert" }, entry.text);
      case "tool":
        return this.used(entry);
    }
  }

  private theirs(text: string) {
    const copy = h("button", { type: "button", className: "plain copy" }, "Copy");
    copy.onclick = () => void copyText(text, copy);
    return h("article", { className: "theirs" }, ...markdown(text), ...(text ? [copy] : []));
  }

  private used({ name, given, text, images, state }: Tool) {
    const row = h("summary", {});
    if (state === "busy") row.append(h("i", { className: "turning" }));
    else row.append(icon(state === "done" ? "done" : "close", 14));
    row.append(wordsOf(name, state === "done"));
    const subject = subjectOf(given);
    if (subject) row.append(h("span", {}, subject));
    if (state === "failed") row.append(h("em", {}, "did not work"));
    if (state === "stopped") row.append(h("em", {}, "stopped"));
    const more = [];
    if (given && Object.keys(given).length) more.push(h("pre", {}, JSON.stringify(given, null, 1)));
    if (text) more.push(h("pre", {}, text));
    const details = h("details", { className: `tool ${state}` }, row, ...more);
    if (!more.length) details.classList.add("plain");
    const film = state === "done" && FILMS.includes(name) && given?.path;
    if (typeof film === "string") {
      const shown = this.films.get(film) ?? filmOf(film, () => this.follows && this.draw());
      this.films.set(film, shown);
      return h("div", { className: "used" }, details, shown);
    }
    if (!images.length) return details;
    const all = images.map((src, i) => {
      const image = h("img", { src, alt: `${wordsOf(name, true)} ${subject}` });
      const button = h("button", { type: "button", title: "Enlarge" }, image);
      button.onclick = () => enlarge(images, i);
      image.onload = () => this.follows && this.draw(); // now its height is known
      return button;
    });
    const pictures = h("div", { className: `pictures ${all.length > 1 ? "many" : ""}` }, ...all);
    return h("div", { className: "used" }, details, pictures);
  }
}
