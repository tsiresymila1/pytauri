// The files that go with the next message: chosen, dropped or pasted, of any type.
import { open } from "pytauri-next/dialog";
import * as api from "../client/apiClient";
import { byId, h } from "../ui/dom";
import { icon, type IconName } from "../ui/icons";
import { enlarge } from "./lightbox";

export type Attached = Awaited<ReturnType<typeof api.chatPaste>>;

const ICONS: Record<Attached["kind"], IconName> = {
  image: "image",
  video: "film",
  pdf: "file",
  model: "box",
  document: "file",
  text: "file",
  other: "file",
};

export class Files {
  private files: Attached[] = [];
  private readonly list = byId("chat-files");
  private readonly onError: (e: unknown) => void;

  constructor(text: HTMLElement, onError: (e: unknown) => void) {
    this.onError = onError;
    byId("chat-attach").onclick = () => void this.ask();
    text.addEventListener("paste", (e) => {
      const files = [...(e.clipboardData?.files ?? [])];
      if (!files.length) return; // some text
      e.preventDefault();
      for (const file of files) void this.paste(file);
    });
  }

  async add(paths: string[]) {
    // one by one: one that cannot be read does not stop the others
    for (const path of paths)
      try {
        this.put(await api.chatAttach({ paths: [path] }));
      } catch (e) {
        this.onError(e);
      }
  }

  /** They go with a message. */
  take(): Attached[] {
    const { files } = this;
    this.files = [];
    this.draw();
    return files;
  }

  get empty() {
    return !this.files.length;
  }

  private async ask() {
    const chosen = await open({ multiple: true });
    if (chosen) await this.add(Array.isArray(chosen) ? chosen : [chosen]);
  }

  private async paste(file: File) {
    try {
      const headers = { "x-name": encodeURIComponent(file.name || "pasted.png") };
      this.put([await api.chatPaste(await file.arrayBuffer(), { headers })]);
    } catch (e) {
      this.onError(e);
    }
  }

  private put(added: Attached[]) {
    const known = new Set(this.files.map((f) => f.path));
    this.files.push(...added.filter((f) => !known.has(f.path)));
    this.draw();
  }

  private draw() {
    this.list.hidden = this.empty;
    this.list.replaceChildren(
      ...this.files.map((file) => {
        const remove = h("button", { type: "button", className: "off", title: "Remove" });
        remove.ariaLabel = `Remove ${file.name}`;
        remove.append(icon("close", 12));
        remove.onclick = () => {
          this.files = this.files.filter((f) => f !== file);
          this.draw();
        };
        const chip = chipOf(file);
        chip.append(remove);
        return chip;
      }),
    );
  }
}

/** A file, as a small card. */
export function chipOf({ path, name, kind, size, pages, preview }: Attached): HTMLElement {
  const chip = h("div", { className: "file", title: name });
  if (preview) {
    const image = h("img", { src: preview, alt: "" });
    image.onclick = () => enlarge([preview], 0, () => api.chatLook({ path }));
    chip.append(image);
  } else chip.append(icon(ICONS[kind], 20));
  if (kind !== "image" || !preview) {
    const about =
      kind === "video" ? "Video" : pages ? `${pages} page${pages > 1 ? "s" : ""}` : weight(size);
    chip.append(h("div", {}, h("strong", {}, name), h("span", {}, about)));
  }
  return chip;
}

const weight = (bytes: number) =>
  bytes < 1e6 ? `${Math.ceil(bytes / 1000)} kB` : `${(bytes / 1e6).toFixed(1)} MB`;
