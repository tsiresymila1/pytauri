// The materials of the file, made real: its colour, with the photo of what its name says.
import * as THREE from "three/webgpu";
import {
  color,
  cross,
  float,
  frontFacing,
  mix,
  normalWorldGeometry,
  positionWorld,
  texture,
  vec2,
  vec3,
} from "three/tsl";
import { type Assets, type Photo, SHARPNESS } from "./assets";
import type { ElementStates } from "./elementStates";
import { styled } from "./look";
import type { Section } from "./section";

const SELECTION = 0x2f8cff;
const CUT = 0x23272e; // the inside of the walls, where they are cut
const ROUGHNESS: Record<string, number> = {
  plaster: 0.92,
  concrete: 0.85,
  wood: 0.62,
  tiles: 0.8,
  metal: 0.35,
  paint: 0.7,
};

/** `original`: from the .glb, named "look|name" by services/merged.py. */
export function realMaterial(
  original: THREE.MeshStandardMaterial,
  { photos }: Assets,
  states: ElementStates,
  section: Section,
): THREE.Material {
  const [look] = original.name.split("|");
  const own = original.color.clone().convertSRGBToLinear(); // the file has the colours of a screen
  const photo = photos[look as keyof typeof photos];
  const { shown, selected } = states.nodes();
  const picture = original.map ? architectsPicture(original.map) : photo && photograph(photo);
  const albedo = picture ? picture.mul(vec3(own.r, own.g, own.b)) : vec3(own.r, own.g, own.b);

  const material = new THREE.MeshPhysicalNodeMaterial({ side: THREE.DoubleSide });
  material.maskNode = shown.and(section.kept);
  if (look === "glass") {
    material.transparent = true;
    material.depthWrite = false;
    material.opacityNode = mix(float(0.28), 0.7, selected);
    material.colorNode = mix(vec3(own.r, own.g, own.b).mul(0.5), color(SELECTION), selected);
    material.roughness = 0.04;
    return material;
  }
  // a solid is closed: seeing the back of a face means looking into a cut
  const outside = frontFacing.or(section.cutting.not()).select(float(1), 0);
  material.colorNode = mix(styled(albedo), color(SELECTION), selected.mul(0.65)).mul(outside);
  material.emissiveNode = color(CUT)
    .mul(outside.oneMinus())
    .add(color(SELECTION).mul(selected).mul(0.12).mul(outside));
  material.roughness = ROUGHNESS[look] ?? 0.8;
  material.metalness = look === "metal" ? 0.6 : 0;
  return material;
}

/** The one chosen by the architect, which came in the file with its place on each face. */
function architectsPicture(map: THREE.Texture) {
  map.anisotropy = SHARPNESS;
  return texture(map).rgb;
}

/**
 * A photo laid on any face without texture coordinates: its horizontal goes along the face,
 * its vertical down the slope. So boards lie flat on walls and tiles run down the roofs.
 */
function photograph({ map, metres, strength, neutral }: Photo) {
  const n = normalWorldGeometry;
  const flat = n.y.abs().greaterThan(0.99);
  const along = cross(vec3(0, 1, 0), n)
    .add(vec3(1e-5, 0, 0))
    .normalize();
  const down = cross(n, along);
  const onSlope = vec2(positionWorld.dot(along), positionWorld.dot(down));
  const place = flat.select(positionWorld.xz, onSlope).div(metres);
  return mix(vec3(1), texture(map, place).rgb.mul(vec3(neutral.r, neutral.g, neutral.b)), strength);
}
