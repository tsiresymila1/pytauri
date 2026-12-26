// Elements of the building moved, turned or resized. The file does not change: only the
// corners of their triangles, from where the file puts them.
import * as THREE from "three/webgpu";
import type { Element } from "../building";
import { elementOf } from "./elementStates";
import type { Viewer } from "./viewer";

export type Change = { move: THREE.Vector3; turn: number; size: THREE.Vector3 };
type Corners = { mesh: THREE.Mesh; first: Float32Array; of: Map<number, number[]> };

const UP = new THREE.Vector3(0, 1, 0);
export const unchanged = (): Change => ({
  move: new THREE.Vector3(),
  turn: 0,
  size: new THREE.Vector3(1, 1, 1),
});

export class Shaper {
  private readonly viewer: Viewer;
  private corners: Corners[] = [];
  private ids = new Map<string, number>();
  private readonly boxes = new Map<number, THREE.Box3>();
  private changes = new Map<string, Change>();

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  /** The building that was just loaded. */
  open(elements: Element[]) {
    this.ids = new Map(elements.map((e) => [e.guid, e.id]));
    this.changes = new Map();
    this.boxes.clear();
    this.corners = [];
    if (!elements.length) return;
    this.viewer.model.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const position = o.geometry.getAttribute("position") as THREE.BufferAttribute;
      const of = new Map<number, number[]>();
      for (let i = 0; i < position.count; i++) {
        const id = elementOf(o, i)!;
        if (!of.has(id)) of.set(id, []);
        of.get(id)!.push(i);
      }
      this.corners.push({ mesh: o, first: Float32Array.from(position.array), of });
    });
  }

  get all(): ReadonlyMap<string, Change> {
    return this.changes;
  }

  changeOf(guid: string): Change {
    const { move, turn, size } = this.changes.get(guid) ?? unchanged();
    return { move: move.clone(), turn, size: size.clone() };
  }

  /** Around the element, where the file puts it. */
  boxOf(guid: string): THREE.Box3 {
    const id = this.ids.get(guid)!;
    let box = this.boxes.get(id);
    if (!box) {
      box = new THREE.Box3();
      const point = new THREE.Vector3();
      for (const { first, of } of this.corners)
        for (const i of of.get(id) ?? []) box.expandByPoint(point.fromArray(first, i * 3));
      this.boxes.set(id, box);
    }
    return box;
  }

  /** `null`: as in the file. */
  set(guid: string, change: Change | null) {
    if (change) this.changes.set(guid, change);
    else this.changes.delete(guid);
    this.apply(guid, change ?? unchanged());
  }

  /** Its triangles, standing at the origin, as in the file. */
  copy(guid: string): THREE.Mesh[] {
    const id = this.ids.get(guid);
    if (id === undefined) throw new Error("this element is not in the building any more");
    const box = this.boxOf(guid);
    const foot = box.getCenter(new THREE.Vector3()).setY(box.min.y);
    return this.corners.flatMap(({ mesh, first, of }) => {
      const own = of.get(id);
      if (!own) return [];
      const uv = mesh.geometry.getAttribute("uv");
      const geometry = new THREE.BufferGeometry();
      const points = own.flatMap((i) => [...first.subarray(i * 3, i * 3 + 3)]);
      geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
      const uvs = uv && own.flatMap((i) => [uv.getX(i), uv.getY(i)]);
      if (uvs) geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
      geometry.translate(-foot.x, -foot.y, -foot.z);
      geometry.computeVertexNormals(); // corners are not shared: the faces stay flat
      const copy = new THREE.Mesh(geometry, this.viewer.materialOf(mesh));
      copy.userData.original = mesh.userData.original;
      return [copy];
    });
  }

  private apply(guid: string, { move, turn, size }: Change) {
    const id = this.ids.get(guid);
    if (id === undefined) return;
    // around the middle of its foot: a wall grows upwards
    const box = this.boxOf(guid);
    const foot = box.getCenter(new THREE.Vector3()).setY(box.min.y);
    const place = new THREE.Matrix4()
      .compose(foot.clone().add(move), new THREE.Quaternion().setFromAxisAngle(UP, turn), size)
      .multiply(new THREE.Matrix4().makeTranslation(foot.negate()));
    const point = new THREE.Vector3();
    for (const { mesh, first, of } of this.corners) {
      const own = of.get(id);
      if (!own) continue;
      const { position } = mesh.geometry.attributes;
      for (const i of own) {
        point.fromArray(first, i * 3).applyMatrix4(place);
        position.setXYZ(i, point.x, point.y, point.z);
      }
      position.needsUpdate = true;
      flatten(mesh.geometry, own);
      mesh.geometry.computeBoundingSphere();
    }
  }
}

/** Normals are those of flat faces: three corners each. */
function flatten(geometry: THREE.BufferGeometry, own: number[]) {
  const { position, normal } = geometry.attributes;
  if (!normal) return;
  const [a, b, c] = [0, 1, 2].map(() => new THREE.Vector3());
  for (let k = 0; k + 2 < own.length; k += 3) {
    [a, b, c].forEach((v, n) => v.fromBufferAttribute(position, own[k + n]));
    const flat = b.sub(a).cross(c.sub(a)).normalize();
    for (let n = 0; n < 3; n++) normal.setXYZ(own[k + n], flat.x, flat.y, flat.z);
  }
  normal.needsUpdate = true;
}
