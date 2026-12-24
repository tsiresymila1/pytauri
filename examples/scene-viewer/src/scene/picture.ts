// How a frame is made: first the shapes alone, to find the corners that get little light,
// then the picture, whose ambient light is dimmed there.
import * as THREE from "three/webgpu";
import { builtinAOContext, mrt, normalView, pass, screenUV } from "three/tsl";
import { ao } from "three/addons/tsl/display/GTAONode.js";

const REACH = 0.7; // metres: how far a corner darkens the walls

export function picture(renderer: THREE.WebGPURenderer, scene: THREE.Scene, camera: THREE.Camera) {
  const shapes = pass(scene, camera);
  shapes.transparent = false;
  shapes.setMRT(mrt({ output: normalView }));
  const corners = ao(shapes.getTextureNode("depth"), shapes.getTextureNode(), camera);
  corners.radius.value = REACH;
  const drawn = pass(scene, camera, { samples: 4 });
  drawn.contextNode = builtinAOContext(corners.getTextureNode().sample(screenUV).r);
  const pipeline = new THREE.RenderPipeline(renderer);
  pipeline.outputNode = drawn;
  return pipeline;
}
