// The objects around the building. All those of a kind are drawn at once: a hundred trees
// cost two draw calls.
import * as THREE from "three/webgpu";
import { texture, vec3 } from "three/tsl";
import type { Triangles } from "./triangles";
import { styled } from "./look";
import { finishOf } from "./finishes";
import { type Lamp, roomAround } from "./lamps";
import { finishMaterial, FREE } from "./materials";
import { loadModel } from "./model";
import { ELEMENT, finishIdOf, isLamp, isShape } from "./shapes";
import type { Viewer } from "./viewer";

export type Placed = {
  kind: string;
  position: THREE.Vector3;
  turn: number;
  size: THREE.Vector3;
  /** Of a lamp: see `Lamp`. */
  power: number;
  warmth: number;
};
type Drawn = { meshes: THREE.InstancedMesh[]; box: THREE.Box3; parts: THREE.Mesh[] };

const FRAME = 0xffc331;
const STREET = { kind: "street-lamp", height: 3.45, power: 6, warmth: 2900 }; // it lights too
const UP = new THREE.Vector3(0, 1, 0);

export class Objects {
  private items: Placed[] = [];
  /** What the lamps were last set for. */
  private lit: { lamps: string; triangles: Triangles | null } = { lamps: "", triangles: null };
  private readonly viewer: Viewer;
  private readonly elements: (guid: string) => THREE.Mesh[];
  private readonly kinds = new Map<string, Promise<Drawn>>();
  private readonly ready = new Map<string, Drawn>();
  private readonly frame = new THREE.Box3Helper(new THREE.Box3(), FRAME);

  /** `elements`: gives the meshes of an element of the building. */
  constructor(viewer: Viewer, elements: (guid: string) => THREE.Mesh[]) {
    this.viewer = viewer;
    this.elements = elements;
    this.frame.visible = false;
    viewer.extras.add(this.frame);
  }

  get all(): readonly Placed[] {
    return this.items;
  }

  /** Read the model of a kind. To do before `add`. */
  async prepare(kind: string) {
    if (!this.kinds.has(kind)) this.kinds.set(kind, this.load(kind));
    try {
      await this.kinds.get(kind);
    } catch (e) {
      this.kinds.delete(kind);
      throw e;
    }
  }

  /** Another building: the copies of its elements mean nothing any more. */
  clear() {
    this.set([]);
    for (const kind of [...this.kinds.keys()].filter((k) => k.startsWith(ELEMENT))) {
      for (const mesh of this.ready.get(kind)?.meshes ?? []) mesh.removeFromParent();
      this.kinds.delete(kind);
      this.ready.delete(kind);
    }
  }

  redraw() {
    this.viewer.redrawAll();
  }

  /** The mouse was released: now the walls are where they will stay. */
  settled() {
    this.viewer.rebuilt();
    this.light();
  }

  set(items: readonly Placed[]) {
    this.items = [...items];
    this.update();
    this.light();
  }

  /** Lamps were moved or changed. Looking for the walls takes time: only when needed. */
  light() {
    const lamps = this.items.flatMap((item): Lamp[] => {
      const { kind, position, power, warmth } = item;
      if (isLamp(kind)) return [{ position, power, warmth, spot: kind === "lamp:spot" }];
      if (kind !== STREET.kind) return [];
      const top = position.clone().setY(position.y + STREET.height * item.size.y);
      return [{ position: top, power: STREET.power, warmth: STREET.warmth, spot: false }];
    });
    const { triangles, environment } = this.viewer;
    const same = JSON.stringify(lamps);
    if (same === this.lit.lamps && triangles === this.lit.triangles) return;
    this.lit = { lamps: same, triangles };
    environment.lamps.set(lamps, (from) => roomAround(from, triangles));
    this.viewer.redraw();
  }

  add(item: Placed) {
    this.set([...this.items, item]);
  }

  remove(item: Placed) {
    this.set(this.items.filter((other) => other !== item));
  }

  move(item: Placed, position: THREE.Vector3) {
    item.position.copy(position);
    this.update();
  }

  /** After an object was moved. */
  update() {
    for (const [kind, drawn] of this.ready) this.arrange(kind, drawn);
    this.viewer.redrawAll();
  }

  /** The object of a mesh that was hit. */
  at(mesh: THREE.Object3D, instance: number): Placed | null {
    return this.items.filter((item) => item.kind === mesh.userData.kind)[instance] ?? null;
  }

  /** Around one of this kind, at the origin. */
  shapeOf(kind: string) {
    return this.ready.get(kind)?.box;
  }

  /** Where it is, and its size. */
  boxOf(item: Placed): THREE.Box3 {
    const box = this.ready.get(item.kind)?.box ?? new THREE.Box3();
    return box.clone().applyMatrix4(matrixOf(item));
  }

  /** Draw a frame around this one, or around nothing. */
  mark(item: Placed | null) {
    const box = item && this.ready.get(item.kind)?.box;
    this.frame.visible = Boolean(box);
    if (box) this.frame.box.copy(box).applyMatrix4(matrixOf(item));
    this.viewer.redraw();
  }

  private arrange(kind: string, drawn: Drawn) {
    const own = this.items.filter((item) => item.kind === kind);
    if (own.length > (drawn.meshes[0]?.instanceMatrix.count ?? 0)) this.enlarge(kind, drawn, own);
    for (const mesh of drawn.meshes) {
      mesh.count = own.length;
      mesh.visible = own.length > 0;
      own.forEach((item, i) => mesh.setMatrixAt(i, matrixOf(item)));
      mesh.instanceMatrix.needsUpdate = true;
      mesh.boundingSphere = null; // computed again by the next click
    }
  }

  private enlarge(kind: string, drawn: Drawn, own: Placed[]) {
    for (const mesh of drawn.meshes) {
      mesh.removeFromParent();
      mesh.dispose();
    }
    drawn.meshes = drawn.parts.map(({ geometry, material }) => {
      const mesh = new THREE.InstancedMesh(geometry, material, Math.max(8, own.length * 2));
      mesh.castShadow = mesh.receiveShadow = !isLamp(kind);
      mesh.frustumCulled = false;
      mesh.userData.kind = kind;
      this.viewer.extras.add(mesh);
      return mesh;
    });
  }

  private async load(kind: string): Promise<Drawn> {
    const copy = kind.startsWith(ELEMENT);
    const parts = copy ? this.elements(kind.slice(ELEMENT.length)) : await loadModel(kind);
    const box = new THREE.Box3();
    for (const part of parts) {
      part.geometry.computeBoundingBox();
      box.union(part.geometry.boundingBox!);
      if (!copy) part.material = this.dress(kind, part.material as THREE.MeshStandardMaterial);
    }
    const drawn = { meshes: [], box, parts };
    this.ready.set(kind, drawn);
    return drawn;
  }

  private dress(kind: string, material: THREE.MeshStandardMaterial | THREE.MeshBasicMaterial) {
    if (material instanceof THREE.MeshBasicMaterial) return material; // the glow of a lamp
    if (!isShape(kind)) return this.material(material);
    const finish = finishOf(finishIdOf(kind)) ?? finishOf("plaster")!;
    return finishMaterial(finish, { ...FREE, ...this.place }, () => this.viewer.redraw());
  }

  private get place() {
    const { section, environment } = this.viewer;
    return { section, environment };
  }

  /** Cut, lit, wet and turned to white with the building. */
  private material({ map, color, roughness, metalness }: THREE.MeshStandardMaterial) {
    const { section, environment } = this.place;
    const material = new THREE.MeshStandardNodeMaterial({ metalness, side: THREE.DoubleSide });
    const own = styled((map ? texture(map).rgb : vec3(1)).mul(vec3(color.r, color.g, color.b)));
    const surface = environment.surface(own, roughness, material);
    material.colorNode = surface.albedo;
    material.roughnessNode = surface.roughness;
    material.emissiveNode = surface.albedo.mul(environment.lamps.light());
    material.maskNode = section.kept;
    return material;
  }
}

function matrixOf({ position, turn, size }: Placed) {
  return new THREE.Matrix4().compose(
    position,
    new THREE.Quaternion().setFromAxisAngle(UP, turn),
    size,
  );
}
