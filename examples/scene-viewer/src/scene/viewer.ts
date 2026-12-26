// The 3D view. It only draws when something changed: a still building costs nothing.
import * as THREE from "three/webgpu";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { type Building, envelope } from "../building";
import type { Assets } from "./assets";
import { boxOf } from "./bounds";
import { Flight } from "./flight";
import { Framing } from "./framing";
import { ElementStates } from "./elementStates";
import { Environment } from "./environment";
import { cutMaterial, FREE, realMaterial } from "./materials";
import { Life } from "./life";
import { Pace } from "./pace";
import { Picture } from "./picture";
import { Triangles } from "./triangles";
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
  readonly life = new Life();
  readonly framing: Framing;
  states = new ElementStates(1);
  model = new THREE.Group();
  /** What was put around the building, see `Objects`. */
  readonly extras = new THREE.Group();
  private readonly cuts = new THREE.Group();
  private cut!: THREE.Material;
  /** Handles: not in photos nor in films. */
  readonly overlay = new THREE.Group();
  /** Around the building, without its land. */
  readonly box = new THREE.Box3();
  /** Called after each frame that is drawn. */
  readonly onDraw: (() => void)[] = [];
  /** The height of the lawn. */
  ground = 0;
  private sorted: Triangles | null = null;
  private driver: Driver | null = null;
  readonly assets: Assets;
  /** The elements that are floors and ceilings. */
  slabs = new Set<number>();
  private readonly renderer: THREE.WebGPURenderer;
  private readonly scene = new THREE.Scene();
  private readonly picture: Picture;
  private stops = 0;
  private stale = true;
  private readonly pace = new Pace();
  private sharp = true;
  private still = 0; // seconds since something moved
  private canRefine = false;
  private playing = true;

  constructor(canvas: HTMLCanvasElement, assets: Assets) {
    this.canvas = canvas;
    this.assets = assets;
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.zoomSpeed = 1.4;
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
    this.framing = new Framing(this, this.renderer);
    this.picture = new Picture(this.renderer, this.scene, this.camera);
    this.scene.add(this.model, this.extras, this.overlay, this.cuts);
    this.section.onChange = (cutting) => (this.cuts.visible = cutting);
  }

  /** Tells which API draws. */
  async start(): Promise<string> {
    await this.renderer.init();
    // a film that is being made keeps its size, whatever the window becomes
    new ResizeObserver(() => this.playing && this.fit()).observe(this.canvas);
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
    this.cuts.clear();
    const flat = building?.elements.filter((e) => e.kind === "Slab") ?? [];
    this.slabs = new Set(flat.map((e) => e.id));
    this.cut = cutMaterial(this);
    const solids: THREE.Mesh[] = [];
    scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.userData.material = o.material.name;
      o.userData.original = o.material;
      if (building) o.material = realMaterial(o.material, this.assets, this);
      o.castShadow = !o.material.transparent;
      o.receiveShadow = true;
      if (building && !o.material.transparent) solids.push(o);
    });
    for (const solid of solids) this.showCut(solid);
    if (building) this.box.copy(boxOf(scene, envelope(building)));
    else this.box.setFromObject(scene);
    this.rebuilt();
    this.ground = ground ?? this.box.min.y - 0.01;
    this.environment.surround(this.box, this.ground);
    this.framing.lookAtModel(false);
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

  /** Give the camera to this driver; `null`: back to the mouse. */
  drive(driver: Driver | null) {
    const before = this.driver;
    this.driver = driver;
    before?.stop();
  }

  /** In stops, on top of what the eye does by itself: at night it opens. */
  get exposure() {
    return this.stops;
  }

  set exposure(stops: number) {
    this.stops = stops;
    this.adapt();
    this.redraw();
  }

  /** At night the eye opens, but not in a room that is lit. */
  private adapt() {
    const { night, lamps } = this.environment;
    const dark = night && 1.5 * night * (1 - lamps.around(this.camera.position));
    this.renderer.toneMappingExposure = 0.85 * 2 ** (this.stops + dark);
  }

  /** A long movement begins, or is over: it must be fluid. `seen`: goes where it will go, so
   * that all that takes time is ready before. */
  hold(on: boolean, seen: (() => void)[] = []) {
    const { width, height } = this.canvas;
    this.pace.hold(on ? width * height : null);
    for (const go of seen) {
      go();
      this.render(0.4);
    }
  }

  /** Something changed: draw again. */
  redraw() {
    this.stale = true;
  }

  /** What there is to meet in the building, as it is now. */
  get triangles(): Triangles {
    return (this.sorted ??= new Triangles(this));
  }

  /** Something else casts a shadow. */
  redrawAll() {
    this.environment.refreshShadows();
    this.redraw();
  }

  /** Elements were hidden, shown or moved: the rain comes in elsewhere. */
  rebuilt() {
    this.sorted = null;
    this.environment.shelter.update(this.triangles, this.box, this.ground);
    this.redrawAll();
  }

  render(scale = 1) {
    this.adapt();
    this.tick();
    this.picture.draw(scale);
  }

  /** The best picture there is. It takes about a second. `before` each of the pictures that
   * are averaged, what moves may go on: it is then blurred, as in a real film. */
  renderFinely(pictures: number, before: (part: number) => void = () => {}) {
    if (!pictures || !this.canRefine) return this.render();
    this.adapt();
    this.picture.restart();
    for (let i = 0; i < pictures; i++) {
      before(i / pictures);
      this.refine();
    }
  }

  private refine() {
    this.tick();
    this.picture.refine((x, y) => this.framing.shift(x, y));
  }

  private tick() {
    // three.js draws a pass once per tick of its own loop; a video is made outside of it
    const { _nodes } = this.renderer as unknown as { _nodes: { nodeFrame: { update(): void } } };
    _nodes.nodeFrame.update();
  }

  play() {
    this.playing = true;
    let last = performance.now();
    this.renderer.setAnimationLoop(() => {
      const now = performance.now();
      const seconds = Math.min(0.1, (now - last) / 1000); // a pause is not a jump
      last = now;
      if (this.driver) this.driver.step(seconds);
      else this.controls.update();
      this.framing.slide(seconds);
      this.still += seconds;
      const { weather } = this.environment;
      if (weather.moving || this.life.moving) {
        weather.step(seconds);
        this.life.step(seconds);
        if (this.life.moving) this.environment.refreshShadows();
        this.stale = true;
      }
      if (this.stale) {
        this.stale = false;
        // the time since the last picture says something only if it was just before
        const scale = this.pace.moving(this.still > seconds ? null : seconds);
        this.still = 0;
        this.sharp = scale === 1;
        this.render(scale);
      } else if (this.canRefine && this.still > CALM && this.picture.unfinished) this.refine();
      else if (!this.sharp && this.still > CALM) {
        this.sharp = true;
        this.render();
      } else return;
      for (const done of [...this.onDraw]) done();
    });
  }

  /** Once there is a picture on the screen: the first one takes time to prepare. */
  drawn(): Promise<void> {
    return new Promise((ok) => {
      let left = 2;
      const seen = () => {
        if (--left > 0) return this.redraw();
        this.onDraw.splice(this.onDraw.indexOf(seen), 1);
        ok();
      };
      this.onDraw.push(seen);
      this.redraw();
      setTimeout(ok, 4000); // nothing is drawn while the screen is locked
    });
  }

  /** Stop drawing by itself: `render` is called for each picture. */
  pause() {
    this.playing = false;
    this.renderer.setAnimationLoop(null);
  }

  resize(width: number, height: number, pixelRatio: number) {
    this.renderer.setPixelRatio(pixelRatio);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.framing.shift();
    this.redraw();
  }

  /** Back to the size of the canvas on the page. */
  fit() {
    this.resize(this.canvas.clientWidth, this.canvas.clientHeight, Math.min(devicePixelRatio, 2));
  }

  /** The same triangles again, for the sections. They are on another branch of the scene:
   * nothing is picked nor measured on them. */
  private showCut(solid: THREE.Mesh) {
    const inside = new THREE.Mesh(solid.geometry, this.cut);
    inside.matrixAutoUpdate = false;
    solid.updateWorldMatrix(true, false);
    inside.matrix.copy(solid.matrixWorld);
    this.cuts.add(inside);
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
