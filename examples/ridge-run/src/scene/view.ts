// The screen: renderer, camera and light, and the size they draw at.
import * as THREE from "three/webgpu";
import { addLight } from "./light";

export class View {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(60, 1, 0.3, 1600);
  readonly sun = addLight(this.scene);
  readonly renderer: THREE.WebGPURenderer;
  /** Share of the full resolution, lowered when the GPU is late. */
  scale = 1;

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGPURenderer({
      canvas,
      antialias: true,
      powerPreference: "high-performance",
    });
    this.renderer.shadowMap.enabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.95;
    addEventListener("resize", () => this.fit());
    this.fit();
  }

  get backend() {
    const { isWebGPUBackend } = this.renderer.backend as { isWebGPUBackend?: boolean };
    return isWebGPUBackend ? "WebGPU" : "WebGL 2";
  }

  /** Fill the window. */
  fit() {
    this.resize(innerWidth, innerHeight, Math.min(devicePixelRatio, 2) * this.scale);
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
    this.renderer.render(this.scene, this.camera);
  }
}
