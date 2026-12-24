// The other vehicles, drawn: one instanced mesh per material and per kind.
import * as THREE from "three/webgpu";
import type { Kind, Vehicle } from "../../sim/traffic";
import { lamps } from "../daylight";

const MAX = 32; // of each kind
const VISIBLE = 420; // metres
const RADIUS = 0.33;
// where the wheels are, same as in tools/car/traffic.py
const WHEELS = {
  saloon: { axles: [1.32, -1.32], track: 0.79 },
  van: { axles: [1.55, -1.45], track: 0.82 },
};
const COLORS = [0xd9dcdc, 0x2a2d30, 0x7b8287, 0x8c1c1a, 0x23405f, 0xb9b1a0, 0x37513f, 0xc77f1f];
const TAIL = { off: 0.16, night: 0.6, braking: 3 };

export class TrafficCars {
  readonly group = new THREE.Group();
  private readonly kinds: Record<Kind, THREE.InstancedMesh[]>;
  private readonly wheels: THREE.InstancedMesh[];
  private readonly shades: THREE.InstancedMesh;
  private readonly place = new THREE.Object3D();
  private readonly wheel = new THREE.Object3D();
  private readonly color = new THREE.Color();

  constructor(model: THREE.Group) {
    const instanced = (name: string, count: number) =>
      model.getObjectByName(name)!.children.map((part) => this.instance(part as THREE.Mesh, count));
    this.kinds = { saloon: instanced("saloon", MAX), van: instanced("van", MAX) };
    this.wheels = instanced("wheel", MAX * 8);
    const shade = new THREE.MeshBasicNodeMaterial({
      color: 0,
      transparent: true,
      opacity: 0.5,
      depthWrite: false,
    });
    this.shades = new THREE.InstancedMesh(
      new THREE.PlaneGeometry(1.7, 4).rotateX(-Math.PI / 2),
      shade,
      MAX * 2,
    );
    this.shades.frustumCulled = false;
    this.group.add(this.shades);
    this.place.rotation.order = "YXZ";
    this.place.add(this.wheel);
  }

  update(all: Vehicle[], from: { x: number; z: number }) {
    const vehicles = all.filter((v) => Math.hypot(v.x - from.x, v.z - from.z) < VISIBLE);
    const used = { saloon: 0, van: 0 };
    let wheels = 0;
    vehicles.forEach((v, i) => {
      this.place.position.set(v.x, v.y, v.z);
      this.place.rotation.set(v.pitch, v.yaw, 0);
      this.place.updateMatrixWorld();
      const slot = used[v.kind]++;
      for (const part of this.kinds[v.kind]) this.put(part, slot, v);
      for (const z of WHEELS[v.kind].axles)
        for (const side of [1, -1])
          this.putWheel(wheels++, side * WHEELS[v.kind].track, z, side, v);
      this.wheel.position.set(0, 0.02, 0);
      this.wheel.rotation.x = 0;
      this.wheel.scale.x = 1;
      this.wheel.updateMatrixWorld();
      this.shades.setMatrixAt(i, this.wheel.matrixWorld);
    });
    for (const kind of ["saloon", "van"] as const)
      for (const part of this.kinds[kind]) show(part, used[kind]);
    for (const part of this.wheels) show(part, wheels);
    show(this.shades, vehicles.length);
  }

  private put(part: THREE.InstancedMesh, slot: number, v: Vehicle) {
    part.setMatrixAt(slot, this.place.matrixWorld);
    if (part.name.endsWith("paint")) part.setColorAt(slot, this.color.setHex(paintOf(v)));
    if (part.name.endsWith("taillight")) {
      const glow = v.braking ? TAIL.braking : Math.max(TAIL.off, TAIL.night * lamps.value);
      part.setColorAt(slot, this.color.setRGB(glow, glow * 0.02, glow * 0.01));
    }
    if (part.name.endsWith("headlight")) {
      const glow = 0.55 + 5 * lamps.value;
      part.setColorAt(slot, this.color.setRGB(glow, glow * 0.95, glow * 0.85));
    }
  }

  private putWheel(index: number, x: number, z: number, side: number, v: Vehicle) {
    this.wheel.position.set(x, RADIUS, z);
    this.wheel.scale.x = side;
    this.wheel.rotation.x = (v.s * v.way) / RADIUS;
    this.wheel.updateMatrixWorld();
    for (const part of this.wheels) part.setMatrixAt(index, this.wheel.matrixWorld);
  }

  private instance(part: THREE.Mesh, count: number) {
    const mesh = new THREE.InstancedMesh(part.geometry, materialOf(part), count);
    mesh.name = part.name;
    mesh.receiveShadow = true;
    mesh.castShadow = part.name.endsWith("paint"); // enough for the outline
    mesh.frustumCulled = false; // they are all over the road
    this.group.add(mesh);
    return mesh;
  }
}

const paintOf = ({ tint, kind }: Vehicle) =>
  kind === "van" && tint < 0.6 ? 0xe4e4e0 : COLORS[Math.floor(tint * COLORS.length)];

/** The colour of the paint and the light of the lamps change with each vehicle. */
function materialOf(part: THREE.Mesh): THREE.Material {
  if (part.name.endsWith("light")) return new THREE.MeshBasicNodeMaterial();
  const material = (part.material as THREE.MeshStandardMaterial).clone();
  if (part.name.endsWith("paint")) material.color.setHex(0xffffff);
  return material;
}

function show(mesh: THREE.InstancedMesh, count: number) {
  mesh.count = count;
  mesh.visible = count > 0;
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
}
