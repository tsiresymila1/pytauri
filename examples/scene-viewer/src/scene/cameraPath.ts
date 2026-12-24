// The flythrough: viewpoints, and a smooth curve through them. Each one keeps its hour, so
// a video may go from the morning to the sunset.
import * as THREE from "three/webgpu";
import type { Viewer } from "./viewer";

type Viewpoint = {
  position: THREE.Vector3;
  target: THREE.Vector3;
  hour: number;
  picture: HTMLCanvasElement;
};
type Sun = { hour: number };

const THUMBNAIL = { width: 128, height: 72 };
const STOPS = 8; // around the building

export class CameraPath {
  readonly viewpoints: Viewpoint[] = [];
  private readonly viewer: Viewer;
  private readonly sun: Sun;

  constructor(viewer: Viewer, sun: Sun) {
    this.viewer = viewer;
    this.sun = sun;
  }

  /** Add where the camera is now. */
  add() {
    const { camera, controls } = this.viewer;
    const ahead = camera.getWorldDirection(new THREE.Vector3());
    const distance = Math.max(1, controls.target.distanceTo(camera.position));
    this.viewpoints.push({
      position: camera.position.clone(),
      target: camera.position.clone().addScaledVector(ahead, distance),
      hour: this.sun.hour,
      picture: this.thumbnail(),
    });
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
      this.add();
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
    this.viewer.drive(null);
    this.show(this.viewpoints[index]);
  }

  /** Put the camera at `t` in [0, 1] along the path, starting and stopping gently. */
  seek(t: number) {
    const eased = t * t * (3 - 2 * t);
    const at = (points: THREE.Vector3[]) =>
      new THREE.CatmullRomCurve3(points, false, "centripetal").getPoint(eased);
    const place = eased * (this.viewpoints.length - 1);
    const [a, b] = [Math.floor(place), Math.ceil(place)].map((i) => this.viewpoints[i].hour);
    this.show({
      position: at(this.viewpoints.map((v) => v.position)),
      target: at(this.viewpoints.map((v) => v.target)),
      hour: a + (b - a) * (place % 1),
    });
  }

  /** Fly through the path on the screen. */
  play(seconds: number) {
    let time = 0;
    this.viewer.drive({
      step: (passed) => {
        time += passed;
        this.seek(Math.min(time / seconds, 1));
        if (time >= seconds) this.viewer.drive(null);
      },
      stop: () => {},
    });
  }

  private show({ position, target, hour }: Omit<Viewpoint, "picture">) {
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
    this.viewer.render();
    picture.getContext("2d")!.drawImage(canvas, (width - w) / 2, (height - h) / 2, w, h);
    return picture;
  }
}
