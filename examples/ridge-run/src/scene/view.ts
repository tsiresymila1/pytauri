// The screen: renderer, camera and sky, and the size they draw at.
import * as THREE from "three/webgpu";
import type { Assets } from "./assets";
import { BUDGET } from "./budget";
import { Mirrors } from "./car/mirrors";
import { MirrorOverlay } from "./mirrorOverlay";
import { postProcessing } from "./postProcessing";
import { addSky } from "./sky";

export class View {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(60, 1, 0.3, 1600);
  readonly sun: THREE.DirectionalLight;
  readonly mirrors = new Mirrors();
  readonly overlay = new MirrorOverlay(this.mirrors);
  readonly renderer: THREE.WebGPURenderer;
  /** Of the resolution: lowered when the GPU is late. */
  scale = 1;

  private readonly pipeline: THREE.RenderPipeline;

  constructor(canvas: HTMLCanvasElement, assets: Assets) {
    this.renderer = new THREE.WebGPURenderer({ canvas, powerPreference: "high-performance" });
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.setBrightness(1);
    this.sun = addSky(this.scene, assets);
    this.pipeline = postProcessing(this.renderer, this.scene, this.camera, this.overlay);
    addEventListener("resize", () => this.fit());
    this.fit();
  }

  get backend() {
    const { isWebGPUBackend } = this.renderer.backend as { isWebGPUBackend?: boolean };
    return isWebGPUBackend ? "WebGPU" : "WebGL 2";
  }

  /** 1: as it was painted. */
  setBrightness(brightness: number) {
    this.renderer.toneMappingExposure = 0.8 * brightness;
  }

  /** Fill the window. */
  fit() {
    const budget = Math.sqrt(BUDGET.pixels / (innerWidth * innerHeight));
    this.resize(innerWidth, innerHeight, Math.min(devicePixelRatio, budget * this.scale));
  }

  resize(width: number, height: number, pixelRatio: number) {
    this.renderer.setPixelRatio(pixelRatio);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  /** Wait for the GPU. Bounded: a hidden window may not draw. */
  async finished() {
    const { device } = this.renderer.backend as unknown as { device?: GPUDevice };
    const limit = new Promise((ok) => setTimeout(ok, 4000));
    await Promise.race([device?.queue.onSubmittedWorkDone(), limit]);
  }

  render() {
    this.pipeline.render();
  }
}
