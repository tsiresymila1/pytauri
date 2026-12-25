// The chat with an agent of the user: Claude, Codex or OpenCode. It works in this window with
// the tools of `agent/`; here is what is said, and what it is given.
import { Channel } from "pytauri-next";
import type { Building, Element, Selection } from "../building";
import * as api from "../client/apiClient";
import { byId, h } from "../ui/dom";
import { icon } from "../ui/icons";
import { type Choice, Completion } from "./completion";
import { Conversation, type Entry, type Said } from "./conversation";
import { type Attached, Files } from "./files";
import { connectLightbox } from "./lightbox";

type Body = Parameters<typeof api.chatSend>[0];
type Agent = Awaited<ReturnType<typeof api.chatAssistants>>[number];
type Card = Awaited<ReturnType<typeof api.chatCard>>;
type Skill = NonNullable<Card["skills"]>[number];
type Waiting = { text: string; files: Attached[] };

const MOST = 30; // elements that are named to the agent
const OURS = "scene-viewer";
const IDEAS = [
  "Make a small house with a terrace to the south",
  "Furnish the living room, and show me",
  "Four pictures of this building at dusk, in the rain",
  "What is the area of each room?",
];

export class Chat {
  private readonly assistant = byId<HTMLSelectElement>("chat-assistant");
  private readonly model = byId<HTMLSelectElement>("chat-model");
  private readonly text = byId<HTMLTextAreaElement>("chat-text");
  private readonly send = byId<HTMLButtonElement>("chat-send");
  private readonly about = byId<HTMLButtonElement>("chat-about");
  private readonly account = byId("chat-account");
  private readonly conversation = new Conversation(byId("chat-said"));
  private readonly files = new Files(this.text, (e) => this.conversation.fail(String(e)));
  private readonly completion: Completion;
  private readonly cards = new Map<string, Card>();
  private readonly building: () => Building | null;
  /** What was written after "@", and the GUID of it. */
  private readonly named = new Map<string, string>();
  private agents: Agent[] = [];
  private skills: Skill[] = [];
  private chosen: Element[] = [];
  private session: string | null = null;
  private id = crypto.randomUUID() as string;
  private waiting: Waiting[] = [];
  private busy = false;
  private stopped = false;
  private since = 0;

  constructor(selection: Selection, building: () => Building | null) {
    this.building = building;
    this.completion = new Completion(this.text, [
      { mark: "/", choices: (word) => this.skillsLike(word) },
      { mark: "@", choices: (word) => this.elementsLike(word) },
    ]);
    connectLightbox();
    selection.onChange((elements) => {
      this.chosen = elements;
      this.about.hidden = !elements.length;
      const [{ name = "" } = {}] = elements;
      const said = elements.length === 1 ? name : `${elements.length} elements`;
      this.about.replaceChildren(icon("arrow", 13), said, icon("close", 12));
    });
    this.about.onclick = () => selection.set([]);
    this.listen();
    this.conversation.onFollow = (follows) => (byId("chat-end").hidden = follows);
    setInterval(() => this.tick(), 1000);
    // asking the agents takes a moment: not before the panel is opened
    const seen = new IntersectionObserver(([{ isIntersecting }]) => {
      if (!isIntersecting) return;
      seen.disconnect();
      void this.listAssistants().catch((e) => this.conversation.fail(String(e)));
    });
    seen.observe(byId("chat"));
  }

  get open() {
    return !byId("chat").hidden;
  }

  /** Files that were dropped here. */
  attach(paths: string[]) {
    void this.files.add(paths);
  }

  private listen() {
    byId<HTMLFormElement>("chat-form").onsubmit = (e) => {
      e.preventDefault();
      if (this.busy) this.stop();
      else this.submit();
    };
    this.text.addEventListener("keydown", (e) => {
      if (this.completion.key(e)) return;
      if (e.key === "Escape" && this.busy) {
        e.stopPropagation();
        this.stop();
      }
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
      e.preventDefault();
      this.submit();
    });
    this.text.addEventListener("input", () => this.fit());
    byId("chat-slash").onclick = () => this.completion.start("/");
    byId("chat-new").onclick = () => this.restart();
    byId("chat-past").onclick = () => void this.showPast();
    byId("chat-end").onclick = () => this.conversation.toEnd();
    byId("chat-check").onclick = () => {
      this.cards.delete(this.assistant.value);
      void this.meet();
    };
    this.assistant.onchange = () => {
      localStorage.setItem("assistant", this.assistant.value);
      this.restart();
      void this.meet();
    };
    this.model.onchange = () => {
      localStorage.setItem(this.modelKey, this.model.value);
      this.model.title = this.model.value;
    };
  }

  // the agents

  private get modelKey() {
    return `model:${this.assistant.value}`;
  }

  private async listAssistants() {
    this.restart();
    this.agents = await api.chatAssistants();
    this.assistant.replaceChildren(
      ...this.agents.map(({ id, name, installed }) =>
        h("option", { value: id, disabled: !installed }, installed ? name : `${name} (not here)`),
      ),
    );
    const here = this.agents.filter((a) => a.installed).map((a) => a.id);
    const last = localStorage.getItem("assistant");
    this.assistant.value = last && here.includes(last) ? last : (here[0] ?? "");
    if (here.length) return this.meet();
    this.text.disabled = this.send.disabled = true;
    this.account.textContent =
      "Install Claude Code, Codex or OpenCode on this computer, sign in, and open the app again.";
  }

  /** Who the user is for this agent, and what it can do: it is asked once. */
  private async meet() {
    const { value } = this.assistant;
    const name = this.agents.find((a) => a.id === value)?.name ?? "It";
    this.model.replaceChildren(h("option", { value: "" }, "…"));
    this.account.textContent = `Asking ${name}…`;
    this.account.classList.remove("wrong");
    byId("chat-login").hidden = true;
    this.skills = [];
    let card = this.cards.get(value);
    if (!card) {
      try {
        card = await api.chatCard({ assistant: value });
      } catch (e) {
        if (value === this.assistant.value) this.account.textContent = String(e);
        return;
      }
      if (card.signed_in) this.cards.set(value, card);
    }
    if (value === this.assistant.value) this.introduce(card); // or another one was chosen
  }

  private introduce({ signed_in, plan, models = [], skills = [] }: Card) {
    const { value } = this.assistant;
    byId("chat-login").hidden = Boolean(signed_in);
    byId("chat-command").textContent = this.agents.find((a) => a.id === value)?.login ?? "";
    this.account.classList.toggle("wrong", !signed_in);
    this.account.title = plan ?? "";
    this.account.textContent = signed_in
      ? [plan || "Ready", `${skills.length} skills`].join(" · ")
      : "Not signed in";
    this.skills = skills;

    const usual = models.find((m) => m.usual);
    const option = ({ id, name }: (typeof models)[number]) =>
      h("option", { value: id, title: id }, name);
    const groups = [...new Set(models.map((m) => m.group ?? ""))].sort();
    const byName = [...models];
    if (groups.length > 1) byName.sort((a, b) => a.name.localeCompare(b.name));
    this.model.replaceChildren(
      h("option", { value: "" }, usual ? `${usual.name} (usual)` : "Usual model"),
      ...groups.flatMap((group) => {
        const own = byName.filter((m) => (m.group ?? "") === group).map(option);
        return group ? [h("optgroup", { label: group }, ...own)] : own;
      }),
    );
    const last = localStorage.getItem(this.modelKey) ?? "";
    this.model.value = models.some((m) => m.id === last) ? last : "";
    this.model.title = this.model.value || usual?.id || "";
  }

  // what is written

  private skillsLike(word: string): Choice[] {
    const rank = ({ name }: Skill) =>
      (name === OURS ? 0 : 1) + (name.toLowerCase().startsWith(word) ? 0 : 2);
    return this.skills
      .filter((s) => s.name.toLowerCase().includes(word))
      .sort((a, b) => rank(a) - rank(b))
      .map(({ name, description }) => ({
        name: `/${name}`,
        about: description,
        insert: `/${name}`,
      }));
  }

  private elementsLike(word: string): Choice[] {
    const building = this.building();
    if (!building) return [];
    const count = new Map<string, number>();
    for (const { name } of building.elements) count.set(name, (count.get(name) ?? 0) + 1);
    const rooms = building.rooms.map(({ name, storey }) => ({
      name,
      about: `Room, ${storey}`,
      insert: `@${name}`,
    }));
    const elements = building.elements.map(({ id, name, kind, storey, guid }) => {
      const insert = `@${name}${count.get(name)! > 1 ? `#${id}` : ""}`;
      this.named.set(insert, guid);
      return { name, about: `${kind}, ${storey}`, insert };
    });
    return [...rooms, ...elements].filter(({ name, about }) =>
      `${name} ${about}`.toLowerCase().includes(word),
    );
  }

  /** "this wall", "@South wall": the agent must know which one. */
  private context(text: string) {
    const lines = [];
    const names = [...this.named].filter(([name]) => text.includes(name));
    if (names.length) lines.push(...names.map(([name, guid]) => `${name} is guid ${guid}`));
    if (this.chosen.length) {
      const some = this.chosen.slice(0, MOST).map((e) => `${e.kind} "${e.name}" guid ${e.guid}`);
      const more = this.chosen.length > MOST ? `, and ${this.chosen.length - MOST} more` : "";
      lines.push(`Selected in the view: ${some.join("; ")}${more}`);
    }
    return lines.length ? `\n\n(${lines.join(". ")})` : "";
  }

  /** The skill that is named, wherever it is in the text. */
  private skillIn(text: string): { skill: Skill | null; text: string } {
    for (const [whole, name] of text.matchAll(/(?<=^|\s)\/(\S+)/g)) {
      const skill = this.skills.find((s) => s.name === name);
      if (skill) return { skill, text: text.replace(whole, "").trim() };
    }
    return { skill: null, text };
  }

  private fit() {
    this.text.style.height = "auto";
    this.text.style.height = `${this.text.scrollHeight}px`;
  }

  // the conversation

  private submit() {
    const text = this.text.value.trim();
    if (!text && this.files.empty) return;
    const message = { text, files: this.files.take() };
    this.text.value = "";
    this.fit();
    this.hidePast();
    if (this.busy) {
      this.waiting.push(message);
      this.tick();
    } else void this.ask(message);
  }

  private stop() {
    this.stopped = true;
    // they are given back to the user, who may have changed their mind
    this.text.value = [...this.waiting.map((w) => w.text), this.text.value].join("\n").trim();
    this.attach(this.waiting.flatMap((w) => w.files.map((f) => f.path)));
    this.waiting = [];
    this.fit();
    byId("chat-doing").textContent = "Stopping…";
    void api.chatStop();
  }

  private async ask({ text, files }: Waiting) {
    if (!this.conversation.entries.length) this.conversation.open([]); // without the ideas
    this.conversation.say(text, files);
    byId("chat-title").textContent = this.title;
    this.work(true);
    const { id } = this;
    const asked = this.skillIn(text);
    const channel = new Channel<Said>((said) => {
      if (said.kind === "session") this.session = said.text;
      else this.conversation.hear(said);
    });
    try {
      await api.chatSend({
        assistant: this.assistant.value,
        model: this.model.value || null,
        session: this.session,
        text: (asked.text || "Look at this.") + this.context(text),
        skill: asked.skill,
        files: files.map((f) => f.path),
        channel: channel as unknown as Body["channel"],
      });
    } catch (e) {
      this.conversation.fail(String(e));
    }
    this.conversation.end();
    this.work(false);
    await api
      .chatKeep({
        id,
        title: this.title,
        assistant: this.assistant.value,
        session: this.session,
        said: this.conversation.entries as never,
      })
      .catch((e) => this.conversation.fail(`This conversation is not kept: ${e}`));
    const next = this.waiting.shift();
    if (next) void this.ask(next);
  }

  private get title() {
    const first = this.conversation.entries.find((e) => e.kind === "mine");
    const text = first?.text || (first?.kind === "mine" && first.files[0]?.name) || "";
    return text.length > 60 ? `${text.slice(0, 60)}…` : text || "New conversation";
  }

  private work(busy: boolean) {
    this.busy = busy;
    this.stopped = false;
    this.since = Date.now();
    this.send.classList.toggle("stop", busy);
    this.send.replaceChildren(icon(busy ? "stop" : "send", busy ? 13 : 18));
    this.send.title = this.send.ariaLabel = busy ? "Stop (Esc)" : "Send (Enter)";
    byId("chat-said").ariaBusy = String(busy);
    for (const other of ["chat-new", "chat-past", "chat-assistant", "chat-model"])
      byId<HTMLButtonElement>(other).disabled = busy;
    this.tick();
  }

  private tick() {
    byId("chat-working").hidden = !this.busy;
    if (!this.busy || this.stopped) return;
    const seconds = Math.round((Date.now() - this.since) / 1000);
    const time =
      seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
    const { length } = this.waiting;
    const after = length ? ` · ${length} message${length > 1 ? "s" : ""} waiting` : "";
    byId("chat-doing").textContent = `Working, ${time}${after}`;
  }

  /** A new one. */
  private restart() {
    if (this.busy) return;
    this.session = null;
    this.id = crypto.randomUUID();
    this.hidePast();
    this.conversation.open([]);
    byId("chat-title").textContent = "New conversation";
    byId("chat-said").replaceChildren(
      h(
        "div",
        { className: "ideas" },
        h("h2", {}, "What shall we make?"),
        h(
          "p",
          { className: "hint" },
          "Files of any type can be dropped here. / for a skill, @ for a part of the building.",
        ),
        ...IDEAS.map((idea) => {
          const button = h("button", { type: "button" }, idea);
          button.onclick = () => {
            this.text.value = idea;
            this.text.focus();
            this.fit();
          };
          return button;
        }),
      ),
    );
  }

  // those before

  private hidePast() {
    byId("chat-talks").hidden = true;
    byId("chat-said").hidden = false;
    byId("chat-past").ariaPressed = "false";
  }

  private async showPast() {
    const list = byId("chat-talks");
    if (!list.hidden) return this.hidePast();
    const talks = await api.chatTalks();
    const name = (id: string) => this.agents.find((a) => a.id === id)?.name ?? id;
    list.replaceChildren(
      ...talks.map(({ id, title, assistant, when }) => {
        const open = h(
          "button",
          { type: "button", className: "plain" },
          h("strong", {}, title),
          h("span", {}, `${name(assistant)} · ${new Date(when).toLocaleString()}`),
        );
        open.onclick = () => void this.goBack(id);
        const remove = h("button", { type: "button", className: "icon", title: "Delete" });
        remove.ariaLabel = `Delete ${title}`;
        remove.append(icon("remove", 15));
        const row = h("div", {}, open, remove);
        remove.onclick = async () => {
          await api.chatForget({ id });
          row.remove();
        };
        return row;
      }),
      ...(talks.length ? [] : [h("p", { className: "hint" }, "Nothing was said yet.")]),
    );
    list.hidden = false;
    byId("chat-said").hidden = true;
    byId("chat-end").hidden = true;
    byId("chat-past").ariaPressed = "true";
  }

  private async goBack(id: string) {
    try {
      const talk = await api.chatTalk({ id });
      const here = this.agents.some((a) => a.id === talk.assistant && a.installed);
      if (here && talk.assistant !== this.assistant.value) {
        this.assistant.value = talk.assistant;
        void this.meet();
      }
      this.hidePast();
      this.id = id;
      this.session = here ? (talk.session ?? null) : null;
      this.conversation.open(talk.said as unknown as Entry[]);
      byId("chat-title").textContent = talk.title;
    } catch (e) {
      this.conversation.fail(String(e));
    }
  }
}
