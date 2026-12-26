// The materials of the file, made real: its colour, with the photo of what its name says.
import * as THREE from "three/webgpu";
import {
  bool,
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
import { type Assets, type Photo, repeated, SHARPNESS } from "./assets";
import type { ElementStates } from "./elementStates";
import type { Finish } from "./finishes";
import { styled } from "./look";
import type { Environment } from "./environment";
import type { Section } from "./section";

const SELECTION = 0x2f8cff;
const CUT = 0x23272e; // the inside of the walls, where they are cut
export const ROUGHNESS: Record<string, number> = {
  plaster: 0.92,
  concrete: 0.85,
  brick: 0.9,
  stone: 0.9,
  wood: 0.62,
  tiles: 0.8,
  ceramic: 0.25,
  grass: 1,
  metal: 0.45,
  chrome: 0.15,
  joinery: 0.55,
  paint: 0.7,
  marble: 0.2,
  granite: 0.35,
  parquet: 0.5,
  slate: 0.6,
  fabric: 1,
};

/** Most metals are painted. */
export const METALNESS: Record<string, number> = { metal: 0.2, chrome: 0.9 };

/** For what is not an element of the building: always shown, never blue. */
export const FREE = { states: { nodes: () => ({ shown: bool(true), selected: float(0) }) } };

type Context = { states: Pick<ElementStates, "nodes">; section: Section; environment: Environment };
type Color = THREE.Node<"vec3">;
type Shine = { roughness: number; metalness: number };

/** `original`: from the .glb, named "look|name" by services/merged.py. */
export function realMaterial(
  original: THREE.MeshStandardMaterial,
  { photos }: Assets,
  context: Context,
): THREE.Material {
  const [look] = original.name.split("|");
  const { r, g, b } = original.color.clone().convertSRGBToLinear(); // it has the colours of a screen
  const own = vec3(r, g, b);
  if (look === "glass") return glass(own, context);
  const photo = photos[look as keyof typeof photos];
  const picture = original.map ? architectsPicture(original.map) : photo && photograph(photo);
  const metalness = METALNESS[look] ?? 0;
  const shine = { roughness: ROUGHNESS[look] ?? 0.8, metalness };
  return solid(picture ? picture.mul(own) : own, shine, context);
}

/** Something else than what the file says. */
export function finishMaterial(finish: Finish, context: Context, onLoad: () => void) {
  const { r, g, b } = new THREE.Color(finish.color ?? "#ffffff");
  const own = vec3(r, g, b);
  if (finish.glass) return glass(own, context);
  const { roughness, metalness = 0, picture, metres = 1 } = finish;
  if (!picture) return solid(own, { roughness, metalness }, context);
  const map = repeated(new THREE.TextureLoader().load(picture, onLoad));
  const photo = { map, metres, strength: 1, neutral: new THREE.Color(1, 1, 1) };
  return solid(photograph(photo), { roughness, metalness }, context);
}

/** The inside of what is cut, a little nearer than it is: a wall that stands exactly on a
 * slab must be seen, not the slab. */
export function cutMaterial({ states, section }: Context) {
  const material = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide });
  material.colorNode = color(CUT);
  material.maskNode = states.nodes().shown.and(section.kept).and(section.cutting);
  Object.assign(material, {
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -4,
  });
  return material;
}

function glass(own: Color, { states, section }: Context) {
  const { shown, selected } = states.nodes();
  const material = new THREE.MeshPhysicalNodeMaterial({ side: THREE.DoubleSide, roughness: 0.04 });
  material.maskNode = shown.and(section.kept);
  material.transparent = true;
  material.depthWrite = false;
  material.opacityNode = mix(float(0.28), 0.7, selected);
  material.colorNode = mix(own.mul(0.5), color(SELECTION), selected);
  return material;
}

function solid(own: Color, shine: Shine, { states, section, environment }: Context) {
  const { shown, selected } = states.nodes();
  const material = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide });
  const { albedo, roughness } = environment.surface(styled(own), shine.roughness, material);
  material.metalness = shine.metalness;
  material.roughnessNode = roughness;
  material.maskNode = shown.and(section.kept);
  // a solid is closed: seeing the back of a face means looking into a cut
  const outside = frontFacing.or(section.cutting.not()).select(float(1), 0);
  material.colorNode = mix(albedo, color(SELECTION), selected.mul(0.65)).mul(outside);
  const lamps = albedo.mul(environment.lamps.light()).mul(outside);
  material.emissiveNode = color(CUT)
    .mul(outside.oneMinus())
    .add(lamps)
    .add(color(SELECTION).mul(selected).mul(0.12).mul(outside));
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
