// The flythrough: viewpoints, and a smooth curve through them. Each one keeps its hour, so
// a video may go from the morning to the sunset.
import * as THREE from "three/webgpu";
import { Flight } from "./flight";
import type { Viewer } from "./viewer";

type Viewpoint = {
  position: THREE.Vector3;
  target: THREE.Vector3;
  hour: number;
  /** Until the next one. */
  seconds: number;
  picture: HTMLCanvasElement;
};
type Sun = { hour: number };

const THUMBNAIL = { width: 128, height: 72 };
const STOPS = 8; // around the building
const SECONDS = 4;

export class CameraPath {
  readonly viewpoints: Viewpoint[] = [];
  private readonly viewer: Viewer;
  private readonly sun: Sun;

  constructor(viewer: Viewer, sun: Sun) {
    this.viewer = viewer;
    this.sun = sun;
  }

  /** Of the whole flight. */
  get seconds() {
    return this.viewpoints.slice(0, -1).reduce((sum, v) => sum + v.seconds, 0);
  }

  /** Add where the camera is now. */
  add(seconds = SECONDS) {
    this.viewpoints.push(this.here(seconds));
  }

  /** The viewpoint is where the camera is now. */
  replace(index: number) {
    this.viewpoints[index] = this.here(this.viewpoints[index].seconds);
  }

  move(index: number, by: number) {
    const [moved] = this.viewpoints.splice(index, 1);
    this.viewpoints.splice(index + by, 0, moved);
  }

  private here(seconds: number): Viewpoint {
    const { camera, controls } = this.viewer;
    const ahead = camera.getWorldDirection(new THREE.Vector3());
    const distance = Math.max(1, controls.target.distanceTo(camera.position));
    return {
      position: camera.position.clone(),
      target: camera.position.clone().addScaledVector(ahead, distance),
      hour: this.sun.hour,
      seconds,
      picture: this.thumbnail(),
    };
  }

  /** Once around the building, from where the camera is. */
  turnAround() {
    const { box, camera } = this.viewer;
    const center = box.getCenter(new THREE.Vector3());
    const from = camera.position.clone().sub(center);
    const [hour, up] = [this.sun.hour, new THREE.Vector3(0, 1, 0)];
    const start = { position: camera.position.clone(), target: center, hour };
    this.clear();
    for (let i = 0; i <= STOPS; i++) {
      const turned = from.clone().applyAxisAngle(up, (i / STOPS) * 2 * Math.PI);
      this.show({ position: turned.add(center), target: center, hour });
      this.add(1.5);
    }
    this.show(start);
  }

  /** Viewpoints that were kept: their pictures are taken again. */
  restore(views: Omit<Viewpoint, "picture">[]) {
    const { camera, controls } = this.viewer;
    const { hour } = this.sun;
    const now = { position: camera.position.clone(), target: controls.target.clone(), hour };
    this.clear();
    for (const view of views) {
      this.show(view);
      this.viewpoints.push({ ...view, picture: this.thumbnail() });
    }
    if (views.length) this.show(now);
  }

  remove(index: number) {
    this.viewpoints.splice(index, 1);
  }

  clear() {
    this.viewpoints.length = 0;
  }

  goTo(index: number) {
    const { position, target, hour } = this.viewpoints[index];
    const from = this.sun.hour;
    const turn = (eased: number) => {
      if (hour !== from) this.sun.hour = from + (hour - from) * eased;
    };
    this.viewer.drive(new Flight(this.viewer, position.clone(), target.clone(), turn));
  }

  /** Put the camera where it is after some seconds, starting and stopping gently. */
  seek(time: number) {
    const views = this.viewpoints;
    if (views.length < 2) return;
    const t = Math.min(1, Math.max(0, time / this.seconds));
    let left = t * t * (3 - 2 * t) * this.seconds;
    let index = 0;
    while (index < views.length - 2 && left > views[index].seconds) left -= views[index++].seconds;
    const part = Math.min(1, left / views[index].seconds);
    const at = (points: THREE.Vector3[]) =>
      new THREE.CatmullRomCurve3(points, false, "centripetal").getPoint(
        (index + part) / (views.length - 1),
      );
    const [a, b] = [views[index].hour, views[index + 1].hour];
    this.show({
      position: at(views.map((v) => v.position)),
      target: at(views.map((v) => v.target)),
      hour: a + (b - a) * part,
    });
  }

  /** Fly on the screen, from this time. `onTime` gets each second, and `null` when it stops. */
  play(from: number, onTime: (time: number | null) => void) {
    let time = from >= this.seconds ? 0 : from;
    this.viewer.drive({
      step: (passed) => {
        time = Math.min(time + passed, this.seconds);
        this.seek(time);
        onTime(time);
        if (time >= this.seconds) this.viewer.drive(null);
      },
      stop: () => onTime(null),
    });
  }

  stop() {
    this.viewer.drive(null);
  }

  private show({ position, target, hour }: Pick<Viewpoint, "position" | "target" | "hour">) {
    const { camera, controls } = this.viewer;
    camera.position.copy(position);
    controls.target.copy(target);
    camera.lookAt(target);
    if (hour !== this.sun.hour) this.sun.hour = hour; // moving the sun costs new shadows
    this.viewer.redraw();
  }

  private thumbnail() {
    const { canvas } = this.viewer;
    const picture = Object.assign(document.createElement("canvas"), THUMBNAIL);
    const { width, height } = THUMBNAIL;
    const scale = Math.max(width / canvas.width, height / canvas.height);
    const [w, h] = [canvas.width * scale, canvas.height * scale];
    this.viewer.overlay.visible = false;
    this.viewer.render();
    this.viewer.overlay.visible = true;
    picture.getContext("2d")!.drawImage(canvas, (width - w) / 2, (height - h) / 2, w, h);
    return picture;
  }
}
