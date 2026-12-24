// The film: viewpoints along a line, the time from one to the next, and the hour of each.
import type { CameraPath } from "../scene/cameraPath";
import { exportVideo } from "../scene/videoExport";
import type { Viewer } from "../scene/viewer";
import { byId, h, sizeOf, status } from "../ui/dom";
import { fill } from "../ui/fluid";
import { icon, type IconName } from "../ui/icons";
import { showTake } from "../ui/take";
import { clock } from "./sunPanel";

export class FilmDock {
  /** Viewpoints were changed. */
  onChange = () => {};
  /** It opened or closed. */
  onOpen = () => {};
  private readonly viewer: Viewer;
  private readonly path: CameraPath;
  private readonly playhead = byId<HTMLInputElement>("playhead");
  private readonly playButton = byId<HTMLButtonElement>("play");
  private playing = false;
  private making = false;

  constructor(viewer: Viewer, path: CameraPath) {
    this.viewer = viewer;
    this.path = path;
    byId("film").onclick = () => this.set(!this.on);
    byId("around").onclick = () => {
      path.turnAround();
      this.refresh();
    };
    byId("export").onclick = () => void this.make();
    this.playButton.onclick = () => (this.playing ? path.stop() : this.play());
    this.playhead.oninput = () => {
      path.stop();
      path.seek(Number(this.playhead.value));
      this.write(Number(this.playhead.value));
    };
    this.refresh();
  }

  get on() {
    return !byId("dock").inert;
  }

  set(on: boolean) {
    byId("dock").inert = !on;
    byId("film").ariaPressed = String(on);
    if (!on) this.path.stop();
    this.onOpen();
  }

  add() {
    this.path.add();
    this.refresh();
    byId("keys").lastElementChild?.scrollIntoView({ behavior: "smooth", inline: "end" });
  }

  refresh() {
    this.onChange();
    const views = this.path.viewpoints;
    const add = h("button", { type: "button", className: "add" }, icon("add"));
    add.append(views.length ? "Add this view" : "Add this view to start a film");
    add.onclick = () => this.add();
    byId("keys").replaceChildren(
      ...views.flatMap((_, i) =>
        i < views.length - 1 ? [this.card(i), this.gap(i)] : [this.card(i)],
      ),
      h("li", {}, add),
    );
    this.playhead.max = String(this.path.seconds || 1);
    const ready = views.length >= 2 && !this.making;
    for (const id of ["play", "export", "playhead"])
      byId<HTMLButtonElement | HTMLInputElement>(id).disabled = !ready;
    this.write(Math.min(Number(this.playhead.value), this.path.seconds));
  }

  /** Render each frame, then show the film. */
  async make() {
    try {
      showTake(await this.export());
      status("");
    } catch (e) {
      status(`The film was not made: ${e}`);
    }
  }

  async export(): Promise<string> {
    const bar = byId<HTMLProgressElement>("progress");
    const fps = Number(byId<HTMLSelectElement>("fps").value);
    this.path.stop();
    this.making = true;
    bar.hidden = false;
    this.refresh();
    const start = performance.now();
    try {
      const film = { fps, size: sizeOf("video-size") };
      return await exportVideo(this.viewer, this.path, film, (done, total) => {
        bar.value = done / total;
        const left = ((performance.now() - start) / done) * (total - done);
        status(`Making the film: ${Math.ceil(left / 1000)} s left`);
      });
    } finally {
      this.making = false;
      bar.hidden = true;
      this.refresh();
    }
  }

  private play() {
    this.path.play(Number(this.playhead.value), (time) => {
      if (time === null) return this.show(false);
      this.playhead.value = String(time);
      this.write(time);
    });
    this.show(true);
  }

  private show(playing: boolean) {
    this.playing = playing;
    this.playButton.replaceChildren(icon(playing ? "pause" : "play"));
  }

  private write(time: number) {
    fill(this.playhead);
    const text = (s: number) =>
      `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
    byId("film-time").textContent = `${text(time)} / ${text(this.path.seconds)}`;
  }

  private card(index: number) {
    const { picture, hour } = this.path.viewpoints[index];
    const go = h("button", { type: "button", className: "shot", title: "Go there" }, picture);
    go.append(h("span", {}, clock(hour)));
    go.ariaLabel = `Viewpoint ${index + 1}`;
    go.onclick = () => {
      this.path.goTo(index);
      const before = this.path.viewpoints.slice(0, index);
      this.playhead.value = String(before.reduce((sum, v) => sum + v.seconds, 0));
      this.write(Number(this.playhead.value));
    };
    const act = (name: IconName, label: string, run: () => void) => {
      const button = h("button", { type: "button", title: label }, icon(name));
      button.ariaLabel = label;
      button.onclick = () => {
        run();
        this.refresh();
      };
      return button;
    };
    const actions = h(
      "div",
      { className: "actions" },
      act("retake", "Take it again from here", () => this.path.replace(index)),
      act("close", "Remove", () => this.path.remove(index)),
    );
    if (index > 0) actions.prepend(act("before", "Earlier", () => this.path.move(index, -1)));
    return h("li", {}, go, actions);
  }

  /** The seconds from a viewpoint to the next. */
  private gap(index: number) {
    const view = this.path.viewpoints[index];
    const input = h("input", { type: "number", min: "0.5", max: "60", step: "0.5" });
    input.value = String(view.seconds);
    input.ariaLabel = `Seconds from viewpoint ${index + 1} to ${index + 2}`;
    input.onchange = () => {
      view.seconds = Math.min(60, Math.max(0.5, Number(input.value) || 4));
      this.refresh();
    };
    return h("li", { className: "gap" }, input, "s");
  }
}
