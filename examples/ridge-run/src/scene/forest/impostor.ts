// A picture of a fir, taken once at the start: what is drawn in place of the far ones.
import * as THREE from "three/webgpu";
import { texture, uv } from "three/tsl";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import type { Assets } from "../assets";
import { firGeometry, HEIGHT } from "./firGeometry";

const WIDTH = 8.4; // metres around the trunk
const PIXELS = 384; // across

/** The branches and their holes, without any light: the far trees are lit like the others. */
export function photographFir(renderer: THREE.WebGPURenderer, { firTwigs }: Assets): THREE.Texture {
  const flat = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, alphaTest: 0.3 });
  const twig = texture(firTwigs, uv());
  flat.colorNode = twig.rgb;
  flat.opacityNode = twig.a;
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(firGeometry(24, 9), flat));
  const half = WIDTH / 2;
  const camera = new THREE.OrthographicCamera(-half, half, HEIGHT + 0.6, 0, 0, 40);
  camera.position.z = 20;
  const picture = new THREE.RenderTarget(PIXELS, PIXELS * 2, {
    type: THREE.HalfFloatType,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
  });
  const [color, alpha] = [
    renderer.getClearColor(new THREE.Color() as never),
    renderer.getClearAlpha(),
  ];
  renderer.setClearColor(0x2c3a1c, 0); // dark green around: no white edges when it is small
  renderer.setRenderTarget(picture);
  renderer.render(scene, camera);
  renderer.setRenderTarget(null);
  renderer.setClearColor(color, alpha);
  return picture.texture;
}

/** Two crossed cards. */
export function impostorGeometry() {
  const card = () =>
    new THREE.PlaneGeometry(WIDTH, HEIGHT + 0.6).translate(0, (HEIGHT + 0.6) / 2, 0);
  const geometry = mergeGeometries([card(), card().rotateY(Math.PI / 2)]);
  const { position, normal, uv: place } = geometry.attributes;
  const v = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    v.set(position.getX(i), 2.5, position.getZ(i)).normalize(); // round, like the real ones
    normal.setXYZ(i, v.x, v.y, v.z);
    place.setY(i, 1 - place.getY(i)); // what is drawn in a texture has its top first
  }
  return geometry;
}
