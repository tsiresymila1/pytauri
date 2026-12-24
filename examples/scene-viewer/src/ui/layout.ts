// The panels float over the view, which never changes its size: opening one costs nothing.
// The building only slides to stay in the middle of what is left.
import type { Viewer } from "../scene/viewer";
import { byId } from "./dom";
import { slideMark } from "./fluid";
import type { Tabs } from "./tabs";

export class Layout {
  private readonly viewer: Viewer;
  private readonly sidebar = byId("sidebar");
  private readonly tree = byId("tree");
  private readonly tabs: Tabs;

  constructor(viewer: Viewer, tabs: Tabs) {
    this.viewer = viewer;
    this.tabs = tabs;
    this.sidebar.onclick = () => {
      this.tree.inert = !this.tree.inert;
      this.sidebar.ariaPressed = String(!this.tree.inert);
      this.update();
    };
    tabs.onChange = () => this.update();
    addEventListener("resize", () => this.update());
    this.update();
  }

  update() {
    const rail = byId("rail");
    const tab = rail.querySelector<HTMLElement>('[aria-selected="true"]');
    slideMark(rail, tab);
    const alone = document.body.classList.contains("presenting");
    const left = this.tree.inert || alone ? 0 : this.tree.offsetWidth;
    const panel = this.tabs.current ? byId("panel").offsetWidth : 0;
    const right = alone ? 0 : panel + rail.offsetWidth;
    this.viewer.framing.cover(left, right);
    const { style } = document.body;
    style.setProperty("--middle", `${(left - right) / 2}px`);
    style.setProperty("--free", `${innerWidth - left - right}px`);
  }
}
