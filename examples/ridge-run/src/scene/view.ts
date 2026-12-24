// The screen: renderer, camera and sky, and the size they draw at.
import * as THREE from "three/webgpu";
import type { Assets } from "./assets";
import { postProcessing } from "./postProcessing";
import { addSky } from "./sky";

/** Pixels drawn at scale 1: full screen costs the same as a window. */
const PIXELS = 1_600_000;

export class View {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(60, 1, 0.3, 1600);
  readonly sun: THREE.DirectionalLight;
  readonly renderer: THREE.WebGPURenderer;
  /** Of the resolution: lowered when the GPU is late. */
  scale = 1;

  private readonly pipeline: THREE.RenderPipeline;

  constructor(canvas: HTMLCanvasElement, assets: Assets) {
    this.renderer = new THREE.WebGPURenderer({ canvas, powerPreference: "high-performance" });
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.8;
    this.sun = addSky(this.scene, assets);
    this.pipeline = postProcessing(this.renderer, this.scene, this.camera);
    addEventListener("resize", () => this.fit());
    this.fit();
  }

  get backend() {
    const { isWebGPUBackend } = this.renderer.backend as { isWebGPUBackend?: boolean };
    return isWebGPUBackend ? "WebGPU" : "WebGL 2";
  }

  /** Fill the window. */
  fit() {
    const budget = Math.sqrt(PIXELS / (innerWidth * innerHeight));
    this.resize(innerWidth, innerHeight, Math.min(devicePixelRatio, budget * this.scale));
  }

  resize(width: number, height: number, pixelRatio: number) {
    this.renderer.setPixelRatio(pixelRatio);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  /**
   * Compile the shaders before the first metres. Bounded: three.js waits for animation
   * frames, which never come while the window is hidden.
   */
  async warmUp() {
    const limit = new Promise((ok) => setTimeout(ok, 3000));
    await Promise.race([this.renderer.compileAsync(this.scene, this.camera), limit]);
  }

  render() {
    this.pipeline.render();
  }
}
