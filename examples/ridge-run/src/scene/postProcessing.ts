// The last steps, all on the GPU: antialiasing, glow of the bright parts, colour.
import * as THREE from "three/webgpu";
import {
  float,
  luminance,
  mix,
  pass,
  renderOutput,
  screenUV,
  smoothstep,
  vec3,
  vec4,
} from "three/tsl";
import { BUDGET } from "./budget";
import { glow } from "./glow";
import type { MirrorOverlay } from "./mirrorOverlay";

export function postProcessing(
  renderer: THREE.WebGPURenderer,
  scene: THREE.Scene,
  camera: THREE.Camera,
  overlay: MirrorOverlay,
) {
  const picture = pass(scene, camera, { samples: BUDGET.samples }).getTextureNode();
  const film = renderOutput(vec4(overlay.over(picture.rgb.add(glow(picture, 0.2))), 1)); // tone mapping, then grading
  const vivid = mix(vec3(luminance(film.rgb)), film.rgb, 1.12);
  const vignette = smoothstep(0.95, 0.35, screenUV.sub(0.5).length()).mul(0.28).add(0.72);
  const pipeline = new THREE.RenderPipeline(renderer);
  pipeline.outputColorTransform = false; // already done by renderOutput
  pipeline.outputNode = vec4(vivid.mul(vignette), float(1));
  return pipeline;
}
