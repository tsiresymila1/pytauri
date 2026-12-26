// Other materials on parts of the building. A part is one material of one element: the
// frame of a window, not its glass. Painted triangles leave the mesh of the file for one
// that shares its vertices: nothing is copied but their numbers.
import * as THREE from "three/webgpu";
import type { Element } from "../building";
import { elementOf } from "./elementStates";
import { type Finish, finishOf } from "./finishes";
import { finishMaterial } from "./materials";
import type { Viewer } from "./viewer";

export type Part = { material: string; guid: string };
type Source = { mesh: THREE.Mesh; triangles: ArrayLike<number>; painted: THREE.Mesh[] };

const keyOf = ({ material, guid }: Part) => `${material}\n${guid}`;

export class Painter {
  private readonly viewer: Viewer;
  private readonly made = new Map<string, THREE.Material>();
  private sources: Source[] = [];
  private guids: string[] = [];
  private finishes = new Map<string, string>();

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  /** The building that was just loaded. */
  open(elements: Element[]) {
    this.guids = elements.map((e) => e.guid);
    this.finishes = new Map();
    this.made.clear();
    this.sources = [];
    this.viewer.model.traverse((o) => {
      if (!(o instanceof THREE.Mesh) || !elements.length) return;
      this.sources.push({ mesh: o, triangles: o.geometry.index!.array, painted: [] });
    });
  }

  partAt(mesh: THREE.Mesh, element: number): Part {
    return { material: mesh.userData.material as string, guid: this.guids[element] };
  }

  /** All the parts of the building that have this material in the file. */
  everywhere(material: string): Part[] {
    const guids = new Set<string>();
    for (const { mesh, triangles } of this.sources) {
      if (mesh.userData.material !== material) continue;
      for (let i = 0; i < triangles.length; i += 3)
        guids.add(this.guids[elementOf(mesh, triangles[i])!]);
    }
    return [...guids].map((guid) => ({ material, guid }));
  }

  /** The materials of the file. */
  get materials(): string[] {
    return [...new Set(this.sources.map((s) => s.mesh.userData.material as string))];
  }

  /** The finish of each painted part. A copy: give it back to `set` to undo. */
  get all(): ReadonlyMap<string, string> {
    return new Map(this.finishes);
  }

  get paints() {
    return [...this.finishes].map(([key, finish]) => {
      const [material, guid] = key.split("\n");
      return { material, guid, finish };
    });
  }

  set(finishes: ReadonlyMap<string, string>) {
    const touched = new Set<string>();
    for (const key of [...finishes.keys(), ...this.finishes.keys()])
      if (finishes.get(key) !== this.finishes.get(key)) touched.add(key.split("\n")[0]);
    this.finishes = new Map(finishes);
    for (const source of this.sources)
      if (touched.has(source.mesh.userData.material as string)) this.rebuild(source);
    this.viewer.redrawAll();
  }

  /** What was kept, for the materials of the file as they are now. When one has another name,
   * the paint goes on the element, but not on its glass. */
  known(paints: { material: string; guid: string; finish: string }[]) {
    const now = new Map<string, string[]>();
    for (const material of this.materials)
      for (const { guid } of this.everywhere(material))
        now.set(guid, [...(now.get(guid) ?? []), material]);
    const found = new Map<string, string>();
    // those whose name is right come last: they win
    const right = ({ guid, material }: Part) => now.get(guid)?.includes(material) ?? false;
    for (const paint of [...paints].sort((a, b) => Number(right(a)) - Number(right(b)))) {
      const { guid, material, finish } = paint;
      const parts = right(paint)
        ? [material]
        : (now.get(guid) ?? []).filter(
            (m) => m.startsWith("glass") === material.startsWith("glass"),
          );
      for (const part of parts) found.set(keyOf({ material: part, guid }), finish);
    }
    return found;
  }

  /** `all`, with these parts painted too; `null`: as in the file. */
  with(parts: Part[], finish: Finish | null): ReadonlyMap<string, string> {
    const next = new Map(this.finishes);
    for (const part of parts) finish ? next.set(keyOf(part), finish.id) : next.delete(keyOf(part));
    return next;
  }

  private rebuild(source: Source) {
    const { mesh, triangles } = source;
    const material = mesh.userData.material as string;
    const groups = new Map<string, number[]>([["", []]]);
    for (let i = 0; i < triangles.length; i += 3) {
      const guid = this.guids[elementOf(mesh, triangles[i])!];
      const finish = this.finishes.get(keyOf({ material, guid })) ?? "";
      if (!groups.has(finish)) groups.set(finish, []);
      groups.get(finish)!.push(triangles[i], triangles[i + 1], triangles[i + 2]);
    }
    for (const old of source.painted) old.removeFromParent();
    const kept = groups.get("")!;
    mesh.visible = kept.length > 0;
    mesh.geometry.setIndex(kept.length ? kept : [0, 0, 0]);
    groups.delete("");
    source.painted = [...groups].map(([finish, own]) => this.copy(mesh, own, finish));
  }

  private copy(mesh: THREE.Mesh, triangles: number[], finish: string) {
    const geometry = new THREE.BufferGeometry();
    for (const [name, attribute] of Object.entries(mesh.geometry.attributes))
      geometry.setAttribute(name, attribute);
    geometry.setIndex(triangles);
    const painted = new THREE.Mesh(geometry, this.material(finish));
    Object.assign(painted.userData, { material: mesh.userData.material, finish });
    painted.castShadow = !painted.material.transparent;
    painted.receiveShadow = true;
    mesh.parent!.add(painted);
    return painted;
  }

  private material(id: string) {
    const known = this.made.get(id);
    if (known) return known;
    // a finish of a newer version of the app: plain white
    const finish = finishOf(id) ?? { id, name: id, roughness: 0.8 };
    const made = finishMaterial(finish, this.viewer, () => this.viewer.redraw());
    this.made.set(id, made);
    return made;
  }
}
