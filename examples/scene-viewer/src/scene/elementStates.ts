// Which elements are shown, and which one is selected: one pixel each in a small texture
// that the shaders read. Hiding a storey changes some bytes, not the scene.
import * as THREE from "three/webgpu";
import { attribute, float, int, ivec2, textureLoad, varying } from "three/tsl";

const WIDTH = 256;
const [SHOWN, SELECTED] = [0, 1]; // channels

export class ElementStates {
  readonly texture: THREE.DataTexture;
  private readonly data: Uint8Array;

  constructor(count: number) {
    const rows = Math.max(1, Math.ceil(count / WIDTH));
    this.data = new Uint8Array(WIDTH * rows * 4);
    for (let i = SHOWN; i < this.data.length; i += 4) this.data[i] = 255;
    this.texture = new THREE.DataTexture(this.data, WIDTH, rows);
    this.texture.needsUpdate = true;
  }

  show(ids: Iterable<number>, visible: boolean) {
    for (const id of ids) this.data[id * 4 + SHOWN] = visible ? 255 : 0;
    this.texture.needsUpdate = true;
  }

  /** Only these ones. */
  select(ids: Iterable<number>) {
    for (let i = SELECTED; i < this.data.length; i += 4) this.data[i] = 0;
    for (const id of ids) this.data[id * 4 + SELECTED] = 255;
    this.texture.needsUpdate = true;
  }

  isShown(id: number) {
    return this.data[id * 4 + SHOWN] > 0;
  }

  /** For the shaders: is the element of this pixel shown, selected? */
  nodes() {
    const id = int(varying(attribute<"float">("_element", "float")).add(0.5));
    const state = textureLoad(this.texture, ivec2(id.mod(WIDTH), id.div(WIDTH)));
    return {
      shown: state.r.greaterThan(0.5),
      selected: state.g.greaterThan(0.5).select(float(1), 0),
    };
  }
}

/** The element of a triangle; `null` when the model is not a building. */
export function elementOf(mesh: THREE.Mesh, corner: number): number | null {
  const owners = mesh.geometry.getAttribute("_element");
  return owners ? Math.round(owners.getX(corner)) : null;
}
