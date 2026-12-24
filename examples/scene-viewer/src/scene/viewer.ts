// The 3D view. It only draws when something changed: a still building costs nothing.
import * as THREE from "three/webgpu";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { type Building, envelope } from "../building";
import type { Assets } from "./assets";
import { boxOf } from "./bounds";
import { Flight } from "./flight";
import { ElementStates } from "./elementStates";
import { Environment } from "./environment";
import { FREE, realMaterial } from "./materials";
import { Picture } from "./picture";
import { Section } from "./section";

/** What moves the camera in place of the mouse: a walk, a flight. */
export interface Driver {
  /** Before each frame, drawn or not. */
  step(seconds: number): void;
  /** Something else takes the camera. */
  stop(): void;
}

const CALM = 0.15; // seconds without a move before the picture is refined

export class Viewer {
  readonly camera = new THREE.PerspectiveCamera(45, 1, 0.1, 2000);
  readonly controls: OrbitControls;
  readonly canvas: HTMLCanvasElement;
  readonly section = new Section();
  readonly environment: Environment;
  states = new ElementStates(1);
  model = new THREE.Group();
  /** What was put around the building, see `Objects`. */
  readonly extras = new THREE.Group();
  /** Handles: not in photos nor in films. */
  readonly overlay = new THREE.Group();
  /** Around the building, without its land. */
  readonly box = new THREE.Box3();
  /** Called after each frame that is drawn. */
  readonly onDraw: (() => void)[] = [];
  /** The height of the lawn. */
  ground = 0;
  /** Goes up when elements are hidden or shown. */
  version = 0;
  private driver: Driver | null = null;
  private readonly assets: Assets;
  private readonly renderer: THREE.WebGPURenderer;
  private readonly scene = new THREE.Scene();
  private readonly picture: Picture;
  private elements = false;
  private stops = 0;
  private stale = true;
  private still = 0; // seconds since something moved
  private canRefine = false;
  /** Pixels hidden by the panels, on the left and on the right: the building is between them. */
  private readonly covered = { left: 0, right: 0 };
  private readonly wanted = { left: 0, right: 0 };

  constructor(canvas: HTMLCanvasElement, assets: Assets) {
    this.canvas = canvas;
    this.assets = assets;
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.maxPolarAngle = Math.PI * 0.53; // hardly under the horizon: not under the lawn
    this.controls.addEventListener("change", () => this.redraw());
    this.controls.addEventListener(
      "start",
      () => this.driver instanceof Flight && this.drive(null),
    );
    this.renderer = new THREE.WebGPURenderer({ canvas });
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.85;
    this.environment = new Environment(this.scene, assets);
    this.environment.onLight = () => (this.exposure = this.stops);
    this.picture = new Picture(this.renderer, this.scene, this.camera);
    this.scene.add(this.model, this.extras, this.overlay);
  }

  /** Tells which API draws. */
  async start(): Promise<string> {
    await this.renderer.init();
    new ResizeObserver(() => this.fit()).observe(this.canvas);
    this.fit();
    this.play();
    const { isWebGPUBackend } = this.renderer.backend as { isWebGPUBackend?: boolean };
    this.canRefine = Boolean(isWebGPUBackend); // too slow elsewhere
    return isWebGPUBackend ? "WebGPU" : "WebGL 2";
  }

  /** Load a .glb in place of the current model. */
  async load(url: string, building: Building | null, ground: number | null) {
    const { scene } = await new GLTFLoader().loadAsync(url);
    this.drive(null);
    this.states = new ElementStates(building?.elements.length ?? 1);
    this.section.clear();
    this.replace(scene);
    scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.userData.material = o.material.name;
      o.userData.original = o.material;
      if (building) o.material = realMaterial(o.material, this.assets, this);
      o.castShadow = !o.material.transparent;
      o.receiveShadow = true;
    });
    if (building) this.box.copy(boxOf(scene, envelope(building)));
    else this.box.setFromObject(scene);
    this.elements = Boolean(building);
    this.environment.shelter.update(scene, this.box, building ? this.states : null);
    this.ground = ground ?? this.box.min.y - 0.01;
    this.environment.surround(this.box, this.ground);
    this.lookAtModel(false);
  }

  /** The material of a mesh of the building, for a copy that is not an element. */
  materialOf(mesh: THREE.Mesh) {
    const { section, environment } = this;
    return realMaterial(mesh.userData.original as THREE.MeshStandardMaterial, this.assets, {
      ...FREE,
      section,
      environment,
    });
  }

  lookAtModel(slowly = true) {
    const size = this.box.getSize(new THREE.Vector3()).length() || 1;
    const center = this.box.getCenter(new THREE.Vector3());
    // further when there is little room between the panels
    const { clientWidth, clientHeight } = this.canvas;
    const free = clientWidth - this.wanted.left - this.wanted.right;
    const back = Math.max(1.05, 1.15 / (free / clientHeight));
    const away = new THREE.Vector3(0.62, 0.2, 0.92).multiplyScalar(size * back);
    this.camera.near = size / 500;
    this.camera.far = size * 40;
    this.camera.updateProjectionMatrix();
    this.go(center.clone().add(away), center, slowly);
  }

  /** Fly there, or be there at once. */
  go(position: THREE.Vector3, target: THREE.Vector3, slowly = true) {
    if (slowly) return this.drive(new Flight(this, position, target));
    this.drive(null);
    this.camera.position.copy(position);
    this.controls.target.copy(target);
    this.camera.lookAt(target);
    this.redraw();
  }

  /** Closer to this, from the same side. */
  frame(box: THREE.Box3) {
    const { target } = this.controls;
    const away = this.camera.position.clone().sub(target).normalize();
    const size = Math.max(1, box.getSize(new THREE.Vector3()).length());
    const center = box.getCenter(new THREE.Vector3());
    this.go(center.clone().addScaledVector(away, size * 1.6), center);
  }

  /** From above, the north at the top. */
  lookFromAbove() {
    const size = this.box.getSize(new THREE.Vector3());
    const center = this.box.getCenter(new THREE.Vector3());
    const height = Math.max(size.x / this.camera.aspect, size.z) * 1.45;
    this.go(center.clone().add(new THREE.Vector3(0, height, 0.01)), center);
  }

  /** Give the camera to this driver; `null`: back to the mouse. */
  drive(driver: Driver | null) {
    const before = this.driver;
    this.driver = driver;
    before?.stop();
  }

  /** In stops, on top of what the eye does by itself: at night it opens. */
  set exposure(stops: number) {
    this.stops = stops;
    this.renderer.toneMappingExposure = 0.85 * 2 ** (stops + 1.5 * this.environment.night);
    this.redraw();
  }

  /** Something changed: draw again. */
  redraw() {
    this.stale = true;
  }

  /** Something else casts a shadow. */
  redrawAll() {
    this.version++;
    this.environment.refreshShadows();
    this.redraw();
  }

  /** Elements were hidden, shown or moved: the rain comes in elsewhere. */
  rebuilt() {
    this.environment.shelter.update(this.model, this.box, this.elements ? this.states : null);
    this.redrawAll();
  }

  render() {
    this.tick();
    this.picture.draw();
  }

  /** The best picture there is. It takes about a second. */
  renderFinely(pictures: number) {
    this.render();
    for (let i = 0; i < pictures && this.canRefine; i++) this.refine();
  }

  private refine() {
    this.tick();
    this.picture.refine((x, y) => this.shift(x, y));
  }

  /** Look a little aside: behind the panels, and by a part of a pixel. */
  private shift(x = 0, y = 0) {
    const { width, height } = this.renderer.getDrawingBufferSize(new THREE.Vector2());
    // a photo has no panels
    const own = width === Math.round(this.canvas.clientWidth * this.renderer.getPixelRatio());
    const middle = (this.covered.right - this.covered.left) / 2;
    const aside = own ? middle * this.renderer.getPixelRatio() : 0;
    this.camera.setViewOffset(width, height, aside + x, y, width, height);
  }

  /** The panels opened or closed: the building slides between them. */
  cover(left: number, right: number) {
    Object.assign(this.wanted, { left, right });
    this.redraw();
  }

  private slide(seconds: number) {
    const near = 1 - Math.exp(-seconds * 11);
    const gap = Math.max(
      Math.abs(this.wanted.left - this.covered.left),
      Math.abs(this.wanted.right - this.covered.right),
    );
    if (gap < 0.5) return;
    this.covered.left += (this.wanted.left - this.covered.left) * near;
    this.covered.right += (this.wanted.right - this.covered.right) * near;
    this.shift();
    this.redraw();
  }

  private tick() {
    // three.js draws a pass once per tick of its own loop; a video is made outside of it
    const { _nodes } = this.renderer as unknown as { _nodes: { nodeFrame: { update(): void } } };
    _nodes.nodeFrame.update();
  }

  play() {
    let last = performance.now();
    this.renderer.setAnimationLoop(() => {
      const now = performance.now();
      const seconds = Math.min(0.1, (now - last) / 1000); // a pause is not a jump
      last = now;
      if (this.driver) this.driver.step(seconds);
      else this.controls.update();
      this.slide(seconds);
      this.still += seconds;
      const { weather } = this.environment;
      if (weather.moving) {
        weather.step(seconds);
        this.stale = true;
      }
      if (this.stale) {
        this.stale = false;
        this.still = 0;
        this.render();
      } else if (this.canRefine && this.still > CALM && this.picture.unfinished) this.refine();
      else return;
      for (const done of this.onDraw) done();
    });
  }

  /** Stop drawing by itself: `render` is called for each picture. */
  pause() {
    this.renderer.setAnimationLoop(null);
  }

  resize(width: number, height: number, pixelRatio: number) {
    this.renderer.setPixelRatio(pixelRatio);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.shift();
    this.redraw();
  }

  /** Back to the size of the canvas on the page. */
  fit() {
    this.resize(this.canvas.clientWidth, this.canvas.clientHeight, Math.min(devicePixelRatio, 2));
  }

  private replace(model: THREE.Group) {
    this.scene.remove(this.model);
    this.model.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.geometry.dispose();
      (o.material as THREE.Material).dispose();
    });
    this.model = model;
    this.scene.add(model);
  }
}
