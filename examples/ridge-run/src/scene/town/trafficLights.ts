// The traffic lights: a mast on each side of a crossing, with three lamps over the lane.
import * as THREE from "three/webgpu";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { type LightColor, type Lights, STOP } from "../../sim/lights";
import { besideRoad, RAIL, type Track } from "../../sim/track";

const HEIGHT = 5.4;
const ARM = 5.4; // from the mast to the lamps over the lane
const LAMPS: [LightColor, number][] = [
  ["red", 0xff1408],
  ["amber", 0xff8a00],
  ["green", 0x00ff66],
];

export class TrafficLights {
  readonly meshes: THREE.InstancedMesh[];
  private readonly lamps: THREE.InstancedMesh;
  private readonly lights: Lights;
  private readonly shown: LightColor[] = [];

  constructor(track: Track, lights: Lights) {
    this.lights = lights;
    const metal = new THREE.MeshStandardNodeMaterial({
      color: 0x15181a,
      roughness: 0.55,
      metalness: 0.4,
    });
    const count = lights.crossings.length * 2;
    const masts = new THREE.InstancedMesh(mastGeometry(), metal, count);
    // far brighter than white when lit: the glow comes from the post-processing
    this.lamps = new THREE.InstancedMesh(
      lampGeometry(),
      new THREE.MeshBasicNodeMaterial(),
      count * 6,
    );
    lights.crossings.forEach((at, crossing) => {
      for (const way of [1, -1]) this.put(track, masts, crossing * 2 + (way > 0 ? 0 : 1), at, way);
    });
    masts.castShadow = true;
    this.meshes = [masts, this.lamps];
    for (const mesh of this.meshes) mesh.computeBoundingSphere();
    this.update();
  }

  update() {
    this.lights.crossings.forEach((_, crossing) => {
      const now = this.lights.color(crossing);
      if (this.shown[crossing] === now) return;
      this.shown[crossing] = now;
      for (const mast of [crossing * 2, crossing * 2 + 1]) this.paint(mast, now);
    });
  }

  private paint(mast: number, now: LightColor) {
    const color = new THREE.Color();
    LAMPS.forEach(([name, hex], i) => {
      color.setHex(hex).multiplyScalar(name === now ? 6 : 0.035);
      for (const head of [0, 1]) this.lamps.setColorAt(mast * 6 + head * 3 + i, color);
    });
    this.lamps.instanceColor!.needsUpdate = true;
  }

  /** `way`: the traffic it is for. The mast is on its right, after the crossing. */
  private put(track: Track, masts: THREE.InstancedMesh, mast: number, at: number, way: number) {
    const point = Math.round((at + way * (STOP - 1)) / track.step);
    const place = new THREE.Object3D();
    place.position.set(...besideRoad(track, point, -way * (RAIL + 0.3), 0));
    const k = point * 3;
    place.rotation.y = Math.atan2(-track.tangent[k] * way, -track.tangent[k + 2] * way); // faces the cars
    place.updateMatrix();
    masts.setMatrixAt(mast, place.matrix);
    const lamp = new THREE.Matrix4();
    HEADS.forEach(([x, y], head) =>
      LAMPS.forEach((_, i) => {
        lamp.makeTranslation(x, y - i * 0.34, 0.17).premultiply(place.matrix);
        this.lamps.setMatrixAt(mast * 6 + head * 3 + i, lamp);
      }),
    );
  }
}

/** Seen from the cars, x goes to their left: over the lane, and on the mast. */
const HEADS = [
  [ARM, HEIGHT + 0.34],
  [0, 3.1],
];

function mastGeometry() {
  return mergeGeometries([
    new THREE.CylinderGeometry(0.07, 0.1, HEIGHT, 12).translate(0, HEIGHT / 2, 0),
    new THREE.CylinderGeometry(0.05, 0.07, ARM, 10)
      .rotateZ(Math.PI / 2)
      .translate(ARM / 2, HEIGHT, 0),
    ...HEADS.map(([x, y]) => new THREE.BoxGeometry(0.42, 1.12, 0.26).translate(x, y - 0.34, 0)),
  ]);
}

const lampGeometry = () => new THREE.SphereGeometry(0.125, 16, 10).scale(1, 1, 0.4);
