// The 3D view: three.js on WebGPU (WebGL 2 where the webview has no WebGPU).
import * as THREE from "three/webgpu";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const HAZE = 0xb8c6d4;

export class Viewer {
  readonly camera = new THREE.PerspectiveCamera(50, 1, 0.1, 2000);
  readonly controls: OrbitControls;
  readonly canvas: HTMLCanvasElement;
  /** Called before each frame; moves the camera. */
  onFrame = () => void this.controls.update();
  private readonly renderer: THREE.WebGPURenderer;
  private readonly scene = new THREE.Scene();
  private readonly sun = new THREE.DirectionalLight(0xfff2dd, 2.6);
  private model: THREE.Object3D | null = null;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.renderer = new THREE.WebGPURenderer({ canvas, antialias: true });
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.85;
  }

  /** Tells which API draws. */
  async start(): Promise<string> {
    await this.renderer.init();
    this.addLight();
    new ResizeObserver(() => this.fit()).observe(this.canvas);
    this.fit();
    this.play();
    const { isWebGPUBackend } = this.renderer.backend as { isWebGPUBackend?: boolean };
    return isWebGPUBackend ? "WebGPU" : "WebGL 2 (no WebGPU here)";
  }

  /** Load a .glb in place of the current model, and look at it. */
  async load(url: string) {
    const { scene: model } = await new GLTFLoader().loadAsync(url);
    model.traverse((o) => {
      if (o instanceof THREE.Mesh) o.castShadow = o.receiveShadow = true;
    });
    if (this.model) this.scene.remove(this.model);
    this.model = model;
    this.scene.add(model);
    this.frame(model);
  }

  render() {
    this.renderer.render(this.scene, this.camera);
  }

  play() {
    this.renderer.setAnimationLoop(() => {
      this.onFrame();
      this.render();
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
  }

  /** Back to the size of the canvas on the page. */
  fit() {
    this.resize(this.canvas.clientWidth, this.canvas.clientHeight, devicePixelRatio);
  }

  private addLight() {
    const { scene, sun } = this;
    scene.background = new THREE.Color(HAZE);
    // image-based light: soft ambient and reflections on PBR materials, no file to ship
    const generator = new THREE.PMREMGenerator(this.renderer);
    scene.environment = generator.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.25;
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.bias = -0.0005;
    scene.add(new THREE.HemisphereLight(0xdde8ff, 0x3a3530, 0.5), sun, sun.target);
  }

  /** Camera, sun, shadows and haze sized to the model. */
  private frame(model: THREE.Object3D) {
    const { camera, controls, sun } = this;
    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3()).length() || 1;
    const center = box.getCenter(new THREE.Vector3());
    const from = (x: number, y: number, z: number) =>
      new THREE.Vector3(x, y, z).multiplyScalar(size).add(center);

    controls.target.copy(center);
    camera.position.copy(from(0.42, 0.3, 0.55));
    camera.near = size / 1000;
    camera.far = size * 20;
    camera.updateProjectionMatrix();

    sun.position.copy(from(0.5, 1, 0.3));
    sun.target.position.copy(center);
    const half = size / 2;
    Object.assign(sun.shadow.camera, {
      left: -half,
      right: half,
      top: half,
      bottom: -half,
      far: size * 3,
    });
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias = size * 0.002; // no shadow acne on flat roofs
    this.scene.fog = new THREE.Fog(HAZE, size * 1.5, size * 6);
  }
}
