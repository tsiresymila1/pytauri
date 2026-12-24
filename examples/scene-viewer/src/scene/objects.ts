// The objects around the building. All those of a kind are drawn at once: a hundred trees
// cost two draw calls.
import * as THREE from "three/webgpu";
import { texture, vec3 } from "three/tsl";
import { styled } from "./look";
import { loadModel } from "./model";
import type { Viewer } from "./viewer";

export type Placed = { kind: string; position: THREE.Vector3; turn: number; size: number };
type Drawn = { meshes: THREE.InstancedMesh[]; box: THREE.Box3; parts: THREE.Mesh[] };

const FRAME = 0xffc331;
const UP = new THREE.Vector3(0, 1, 0);

export class Objects {
  private items: Placed[] = [];
  private readonly viewer: Viewer;
  private readonly kinds = new Map<string, Promise<Drawn>>();
  private readonly ready = new Map<string, Drawn>();
  private readonly frame = new THREE.Box3Helper(new THREE.Box3(), FRAME);

  constructor(viewer: Viewer) {
    this.viewer = viewer;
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

  set(items: readonly Placed[]) {
    this.items = [...items];
    this.update();
  }

  add(item: Placed) {
    this.set([...this.items, item]);
  }

  remove(item: Placed) {
    this.set(this.items.filter((other) => other !== item));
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
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.frustumCulled = false;
      mesh.userData.kind = kind;
      this.viewer.extras.add(mesh);
      return mesh;
    });
  }

  private async load(kind: string): Promise<Drawn> {
    const parts = await loadModel(kind);
    const box = new THREE.Box3();
    for (const part of parts) {
      part.geometry.computeBoundingBox();
      box.union(part.geometry.boundingBox!);
      part.material = this.material(part.material as THREE.MeshStandardMaterial);
    }
    const drawn = { meshes: [], box, parts };
    this.ready.set(kind, drawn);
    return drawn;
  }

  /** Cut and turned to white with the building. */
  private material({ map, color, roughness, metalness }: THREE.MeshStandardMaterial) {
    const material = new THREE.MeshStandardNodeMaterial({ roughness, metalness });
    material.side = THREE.DoubleSide;
    const own = vec3(color.r, color.g, color.b);
    material.colorNode = styled(map ? texture(map).rgb.mul(own) : own);
    material.maskNode = this.viewer.section.kept;
    return material;
  }
}

function matrixOf({ position, turn, size }: Placed) {
  const rotation = new THREE.Quaternion().setFromAxisAngle(UP, turn);
  return new THREE.Matrix4().compose(position, rotation, new THREE.Vector3(size, size, size));
}
