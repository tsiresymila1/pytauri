// The 3D view. It only draws when something changed: a still building costs nothing.
import * as THREE from "three/webgpu";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { type Building, envelope } from "../building";
import type { Assets } from "./assets";
import { boxOf } from "./bounds";
import { ElementStates } from "./elementStates";
import { Environment } from "./environment";
import { realMaterial } from "./materials";
import { picture } from "./picture";
import { Section } from "./section";

/** What moves the camera in place of the mouse: a walk, a flight. */
export interface Driver {
  /** Before each frame, drawn or not. */
  step(seconds: number): void;
  /** Something else takes the camera. */
  stop(): void;
}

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
  private readonly pipeline: THREE.RenderPipeline;
  private stale = true;

  constructor(canvas: HTMLCanvasElement, assets: Assets) {
    this.canvas = canvas;
    this.assets = assets;
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.maxPolarAngle = Math.PI * 0.53; // hardly under the horizon: not under the lawn
    this.controls.addEventListener("change", () => this.redraw());
    this.renderer = new THREE.WebGPURenderer({ canvas });
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.85;
    this.environment = new Environment(this.scene, assets);
    this.pipeline = picture(this.renderer, this.scene, this.camera);
    this.scene.add(this.model, this.extras);
  }

  /** Tells which API draws. */
  async start(): Promise<string> {
    await this.renderer.init();
    new ResizeObserver(() => this.fit()).observe(this.canvas);
    this.fit();
    this.play();
    const { isWebGPUBackend } = this.renderer.backend as { isWebGPUBackend?: boolean };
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
      if (building) o.material = realMaterial(o.material, this.assets, this);
      o.castShadow = !o.material.transparent;
      o.receiveShadow = true;
    });
    if (building) this.box.copy(boxOf(scene, envelope(building)));
    else this.box.setFromObject(scene);
    this.ground = ground ?? this.box.min.y - 0.01;
    this.environment.surround(this.box, this.ground);
    this.lookAtModel();
  }

  lookAtModel() {
    this.drive(null);
    const size = this.box.getSize(new THREE.Vector3()).length() || 1;
    const center = this.box.getCenter(new THREE.Vector3());
    const back = Math.max(1.05, 1.35 / this.camera.aspect); // further in a narrow window
    this.controls.target.copy(center);
    this.camera.position
      .copy(center)
      .add(new THREE.Vector3(0.62, 0.2, 0.92).multiplyScalar(size * back));
    this.camera.near = size / 500;
    this.camera.far = size * 40;
    this.camera.updateProjectionMatrix();
    this.redraw();
  }

  /** Closer to this, from the same side. */
  frame(box: THREE.Box3) {
    this.drive(null);
    const { target } = this.controls;
    const away = this.camera.position.clone().sub(target).normalize();
    const size = Math.max(1, box.getSize(new THREE.Vector3()).length());
    box.getCenter(target);
    this.camera.position.copy(target).addScaledVector(away, size * 1.6);
    this.redraw();
  }

  /** From above, the north at the top. */
  lookFromAbove() {
    this.drive(null);
    const size = this.box.getSize(new THREE.Vector3());
    const center = this.box.getCenter(new THREE.Vector3());
    this.controls.target.copy(center);
    const height = Math.max(size.x / this.camera.aspect, size.z) * 1.45;
    this.camera.position.set(center.x, center.y + height, center.z + 0.01);
    this.redraw();
  }

  /** Give the camera to this driver; `null`: back to the mouse. */
  drive(driver: Driver | null) {
    const before = this.driver;
    this.driver = driver;
    before?.stop();
  }

  set exposure(value: number) {
    this.renderer.toneMappingExposure = value;
    this.redraw();
  }

  /** Something changed: draw again. */
  redraw() {
    this.stale = true;
  }

  /** What hides or shows elements changes the shadows too. */
  redrawAll() {
    this.version++;
    this.environment.refreshShadows();
    this.redraw();
  }

  render() {
    // three.js draws a pass once per tick of its own loop; a video is made outside of it
    const { _nodes } = this.renderer as unknown as { _nodes: { nodeFrame: { update(): void } } };
    _nodes.nodeFrame.update();
    this.pipeline.render();
  }

  play() {
    let last = performance.now();
    this.renderer.setAnimationLoop(() => {
      const now = performance.now();
      const seconds = Math.min(0.1, (now - last) / 1000); // a pause is not a jump
      last = now;
      if (this.driver) this.driver.step(seconds);
      else this.controls.update();
      if (!this.stale) return;
      this.stale = false;
      this.render();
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
