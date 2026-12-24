// Many materials, one draw call: the colour, the metal, the roughness and the varnish of
// each part are kept in its vertices. What costs is the number of objects, not triangles.
import * as THREE from "three/webgpu";
import { attribute, normalWorld, vec3 } from "three/tsl";
import { cabinShadow } from "./car/cabinLight";
import { skyLight } from "./daylight";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

const materials = new Map<boolean, THREE.MeshPhysicalNodeMaterial>();

/**
 * Merge the opaque meshes of `group` (its own children only), except those of `apart`.
 * `inside`: they are in the car, where the sun only comes through the windows.
 */
export function mergeParts(group: THREE.Object3D, apart: RegExp, inside = false) {
  const parts = group.children.filter(
    (o): o is THREE.Mesh => o instanceof THREE.Mesh && !apart.test(o.name),
  );
  if (parts.length < (inside ? 1 : 2)) return;
  const merged = new THREE.Mesh(mergeGeometries(parts.map(withFinish)), finishMaterial(inside));
  merged.name = `${group.name}-merged`;
  group.remove(...parts);
  group.add(merged);
}

function withFinish(part: THREE.Mesh) {
  const { attributes, index } = part.geometry;
  const {
    color,
    metalness,
    roughness,
    clearcoat = 0,
    emissive,
    emissiveIntensity,
  } = part.material as THREE.MeshPhysicalMaterial;
  const count = attributes.position.count;
  const paint = new Float32Array(count * 3);
  const finish = new Float32Array(count * 4);
  const glow = emissive.r * emissiveIntensity;
  for (let i = 0; i < count; i++) {
    const shade = attributes.color ? attributes.color.getX(i) : 1; // the contact shadow
    paint.set([color.r * shade, color.g * shade, color.b * shade], i * 3);
    finish.set([metalness, roughness, clearcoat, glow], i * 4);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", attributes.position);
  geometry.setAttribute("normal", attributes.normal);
  geometry.setAttribute("color", new THREE.BufferAttribute(paint, 3));
  geometry.setAttribute("finish", new THREE.BufferAttribute(finish, 4));
  return geometry.setIndex(index);
}

function finishMaterial(inside: boolean) {
  const known = materials.get(inside);
  if (known) return known;
  const finish = attribute<"vec4">("finish", "vec4");
  const color = attribute<"vec3">("color", "vec3");
  const material = new THREE.MeshPhysicalNodeMaterial({
    side: THREE.DoubleSide,
    clearcoatRoughness: 0.03,
  });
  material.colorNode = color;
  material.metalnessNode = finish.x;
  material.roughnessNode = finish.y;
  if (!inside) material.clearcoatNode = finish.z;
  // inside, light also bounces from every side: the sky alone would leave it black
  const bounced = inside ? skyLight(color, normalWorld.y.mul(0.35).add(0.35)).mul(0.5) : vec3(0);
  material.emissiveNode = color.mul(finish.w).add(bounced);
  if (inside) Object.assign(material, { receivedShadowNode: cabinShadow }); // its type is wrong
  materials.set(inside, material);
  return material;
}
