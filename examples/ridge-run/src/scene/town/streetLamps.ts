// Lamps along the pavements of the town. Their light on the road is in its shader.
import * as THREE from "three/webgpu";
import { color } from "three/tsl";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { besideRoad, RAIL, type Track } from "../../sim/track";
import { lamps } from "../daylight";

export const LAMP_SPACING = 7; // points of the road
const HEIGHT = 7;
const ARM = 2.4; // metres over the road

export function buildStreetLamps(track: Track) {
  const { start, points } = track.town;
  const count = Math.floor(points / LAMP_SPACING);
  const metal = new THREE.MeshStandardNodeMaterial({
    color: 0x23282b,
    roughness: 0.5,
    metalness: 0.6,
  });
  const light = new THREE.MeshStandardNodeMaterial({ color: 0x999080 });
  light.emissiveNode = color(0xffb868).mul(lamps).mul(9);
  const poles = new THREE.InstancedMesh(poleGeometry(), metal, count);
  const heads = new THREE.InstancedMesh(
    new THREE.BoxGeometry(0.2, 0.05, 0.62).translate(0, HEIGHT - 0.06, ARM),
    light,
    count,
  );
  const place = new THREE.Object3D();
  for (let i = 0; i < count; i++) {
    const point = start + Math.round((i + 0.5) * LAMP_SPACING);
    const side = i % 2 ? 1 : -1;
    place.position.set(...besideRoad(track, point, side * (RAIL + 0.7), 0));
    const k = point * 3;
    // its z axis looks across the road
    place.rotation.y = Math.atan2(-track.tangent[k + 2] * side, track.tangent[k] * side);
    place.updateMatrix();
    poles.setMatrixAt(i, place.matrix);
    heads.setMatrixAt(i, place.matrix);
  }
  for (const mesh of [poles, heads]) mesh.computeBoundingSphere();
  poles.castShadow = true;
  return [poles, heads];
}

function poleGeometry() {
  return mergeGeometries([
    new THREE.CylinderGeometry(0.05, 0.09, HEIGHT, 10).translate(0, HEIGHT / 2, 0),
    new THREE.CylinderGeometry(0.035, 0.05, ARM, 8)
      .rotateX(Math.PI / 2)
      .translate(0, HEIGHT, ARM / 2),
    new THREE.BoxGeometry(0.26, 0.09, 0.75).translate(0, HEIGHT, ARM),
  ]);
}
