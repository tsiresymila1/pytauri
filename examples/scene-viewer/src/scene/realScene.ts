// The scene as it is now, for another program: a .glb with plain materials. What the shaders
// do here, the photos laid on the walls and the elements that are hidden, is worked out.
import * as THREE from "three/webgpu";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";
import type { Photo } from "./assets";
import { elementOf } from "./elementStates";
import { type Finish, finishOf } from "./finishes";
import { colorOf, type Lamp } from "./lamps";
import { GAIT, posed } from "./life";
import { isWhiteModel } from "./look";
import { METALNESS, ROUGHNESS } from "./materials";
import { ELEMENT, finishIdOf, isLamp, isShape } from "./shapes";
import type { Viewer } from "./viewer";

const LAND = 1500; // metres
const LAWN = 0x6b7d3c;
const SAND = 0xd9c09a;

/** Metres. Two faces in the same place shade each other: Blender draws them black. Those of each
 * element come out a little, never as much as those of its neighbours; a ceiling comes out
 * further than the foot of the walls that stand on it. */
const apart = (element: number, slab: boolean) =>
  ((element * 37) % 23) * 1e-4 + (slab ? 0.0025 : 0);

type Size = { width: number; height: number };
type Drawn = { kind: string; height: number; original: THREE.Material };
type Made = { material: THREE.MeshStandardMaterial; metres: number | null };

/** The shot and the scene in one piece: see `realistic.parts` in Python. */
export async function realScene(viewer: Viewer, lamps: Lamp[], size: Size, samples: number) {
  const scene = await new Plain(viewer).make();
  const { camera, environment } = viewer;
  const { weather } = environment;
  const ahead = camera.getWorldDirection(new THREE.Vector3()).multiplyScalar(5);
  const shot = {
    from_: camera.position.toArray(),
    to: camera.position.clone().add(ahead).toArray(),
    fov: camera.fov,
    ...size,
    samples,
    sun: environment.towardsSun.toArray(),
    clouds: Math.min(1, Math.max(0, weather.clouds.value)),
    weather: weather.kind,
    exposure: viewer.exposure,
    white: isWhiteModel(),
    lamps: lamps.map(({ position, power, warmth, spot }) => ({
      position: position.toArray(),
      power,
      color: colorOf(warmth).toArray(),
      spot,
    })),
  };
  const text = new TextEncoder().encode(JSON.stringify(shot));
  const body = new Uint8Array(4 + text.length + scene.byteLength);
  new DataView(body.buffer).setUint32(0, text.length, true);
  body.set(text, 4);
  body.set(new Uint8Array(scene), 4 + text.length);
  return body.buffer;
}

class Plain {
  private readonly viewer: Viewer;
  private readonly group = new THREE.Group();
  private readonly known = new Map<string, Promise<Made>>();

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  async make(): Promise<ArrayBuffer> {
    await this.building();
    await this.objects();
    this.land();
    this.sky();
    const made = await new GLTFExporter().parseAsync(this.group, { binary: true });
    return made as ArrayBuffer;
  }

  private async building() {
    const { model, states, slabs } = this.viewer;
    model.updateMatrixWorld(true);
    const meshes: THREE.Mesh[] = [];
    model.traverse((o) => void (o instanceof THREE.Mesh && o.visible && meshes.push(o)));
    for (const mesh of meshes) {
      const { index, attributes } = mesh.geometry;
      const count = index ? index.count : attributes.position.count;
      const corners: number[] = [];
      const out: number[] = []; // of each triangle
      for (let i = 0; i < count; i += 3) {
        const at = [0, 1, 2].map((k) => (index ? index.getX(i + k) : i + k));
        const element = elementOf(mesh, at[0]);
        if (element !== null && !states.isShown(element)) continue;
        corners.push(...at);
        out.push(element === null ? 0 : apart(element, slabs.has(element)));
      }
      if (!corners.length) continue;
      const { finish, original } = mesh.userData;
      const made = await this.material(
        finish ? { finish } : { original: original ?? mesh.material },
      );
      this.add(mesh, corners, mesh.matrixWorld, made, out);
    }
  }

  /** Those of the library are drawn many times: they stay copies of one. */
  private async objects() {
    const place = new THREE.Matrix4();
    for (const mesh of this.viewer.extras.children) {
      if (!(mesh instanceof THREE.InstancedMesh) || !mesh.visible) continue;
      const { kind, height, original } = mesh.userData as Drawn;
      if (isLamp(kind)) continue; // its light is enough
      const built = isShape(kind) || kind.startsWith(ELEMENT);
      const made = await this.material(isShape(kind) ? { finish: finishIdOf(kind) } : { original });
      const { index, attributes } = mesh.geometry;
      const count = index ? index.count : attributes.position.count;
      const corners = Array.from({ length: count }, (_, i) => (index ? index.getX(i) : i));
      for (let i = 0; i < mesh.count; i++) {
        mesh.getMatrixAt(i, place);
        if (built) {
          this.add(mesh, corners, place, made);
          continue;
        }
        const gait = mesh.geometry.getAttribute(GAIT);
        const bare = this.bare(mesh.geometry);
        const body = gait ? posed(bare, height, gait.getX(i), gait.getY(i)) : bare;
        const copy = new THREE.Mesh(body, made.material);
        copy.applyMatrix4(place);
        this.group.add(copy);
      }
    }
  }

  private readonly bared = new Map<THREE.BufferGeometry, THREE.BufferGeometry>();
  /** Without what only our shaders read. */
  private bare(geometry: THREE.BufferGeometry) {
    let own = this.bared.get(geometry);
    if (!own) {
      own = new THREE.BufferGeometry().setIndex(geometry.index);
      for (const name of ["position", "normal", "uv", "color"])
        if (geometry.getAttribute(name)) own.setAttribute(name, geometry.getAttribute(name));
      this.bared.set(geometry, own);
    }
    return own;
  }

  private land() {
    const { environment, ground, box, assets } = this.viewer;
    const { grass } = assets;
    const sand = environment.around === "sand";
    const { x, z } = box.getCenter(new THREE.Vector3());
    const plane = new THREE.PlaneGeometry(LAND, LAND).rotateX(-Math.PI / 2).translate(x, 0, z);
    const { position, uv } = plane.attributes;
    for (let i = 0; i < uv.count; i++)
      uv.setXY(i, position.getX(i) / grass.metres, -position.getZ(i) / grass.metres);
    const material = plain({
      look: "ground",
      own: new THREE.Color(sand ? SAND : LAWN),
      roughness: 1,
      photo: { ...grass, strength: sand ? 0.25 : 1 },
    });
    const land = new THREE.Mesh(plane, material);
    land.position.y = ground - 0.005; // what lies on the lawn is over it
    this.group.add(land);
  }

  /** Its photo, on something that is not drawn. */
  private sky() {
    const material = plain({ look: "sky", own: new THREE.Color(1, 1, 1) });
    material.map = this.viewer.assets.sky.clone();
    Object.assign(material.map, { flipY: false, userData: { mimeType: "image/jpeg" } });
    const carrier = new THREE.Mesh(new THREE.PlaneGeometry(0.01, 0.01), material);
    carrier.position.y = this.viewer.ground - 50;
    this.group.add(carrier);
  }

  /** These corners of a mesh, where they are in the world. */
  private add(
    mesh: THREE.Mesh,
    corners: number[],
    place: THREE.Matrix4,
    { material, metres }: Made,
    out: number[] = [],
  ) {
    const { position, normal, uv } = mesh.geometry.attributes;
    const turn = new THREE.Matrix3().getNormalMatrix(place);
    const [points, normals, places] = [[] as number[], [] as number[], [] as number[]];
    const three = [0, 1, 2].map(() => new THREE.Vector3());
    const [flat, side, n] = [0, 1, 2].map(() => new THREE.Vector3());
    for (let i = 0; i + 2 < corners.length; i += 3) {
      three.forEach((v, k) => v.fromBufferAttribute(position, corners[i + k]).applyMatrix4(place));
      flat.subVectors(three[1], three[0]).cross(side.subVectors(three[2], three[0])).normalize();
      three.forEach((v, k) => {
        v.addScaledVector(flat, out[i / 3] ?? 0);
        points.push(v.x, v.y, v.z);
        if (normal)
          n.fromBufferAttribute(normal, corners[i + k])
            .applyMatrix3(turn)
            .normalize();
        else n.copy(flat);
        normals.push(n.x, n.y, n.z);
        if (metres) places.push(...laid(v, flat, metres));
        else if (uv && material.map) places.push(uv.getX(corners[i + k]), uv.getY(corners[i + k]));
      });
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
    geometry.setAttribute("normal", new THREE.Float32BufferAttribute(normals, 3));
    if (places.length) geometry.setAttribute("uv", new THREE.Float32BufferAttribute(places, 2));
    this.group.add(new THREE.Mesh(geometry, material));
  }

  private material(from: { finish: string } | { original: THREE.Material }): Promise<Made> {
    const key = "finish" in from ? `finish ${from.finish}` : from.original.uuid;
    if (!this.known.has(key))
      this.known.set(
        key,
        "finish" in from
          ? ofFinish(finishOf(from.finish) ?? finishOf("plaster")!)
          : Promise.resolve(this.ofFile(from.original as THREE.MeshStandardMaterial)),
      );
    return this.known.get(key)!;
  }

  /** The same as `realMaterial`, that makes it for our shaders. */
  private ofFile(original: THREE.MeshStandardMaterial): Made {
    const [look, name] = original.name.split("|");
    if (name === undefined) return { material: original, metres: null }; // of the library
    const own = original.color.clone().convertSRGBToLinear();
    const known = this.viewer.assets.photos;
    const photo = known[look as keyof typeof known] as Photo | undefined;
    const shine = { roughness: ROUGHNESS[look] ?? 0.8, metalness: METALNESS[look] ?? 0 };
    if (look === "glass") {
      const frosted = !/clear/i.test(name);
      return { material: plain({ look, own, glass: true, frosted }), metres: null };
    }
    if (original.map) {
      const neutral = new THREE.Color(1, 1, 1);
      const given = { map: original.map, neutral, strength: 1, metres: 1 };
      return { material: plain({ look, own, photo: given, ...shine }), metres: null };
    }
    return { material: plain({ look, own, photo, ...shine }), metres: photo?.metres ?? null };
  }
}

async function ofFinish(finish: Finish): Promise<Made> {
  const { id, color, picture, metres = 1, roughness, metalness, glass } = finish;
  const own = new THREE.Color(color ?? "#ffffff");
  let photo: Photo | undefined;
  if (picture) {
    const map = await new THREE.TextureLoader().loadAsync(picture);
    map.colorSpace = THREE.SRGBColorSpace;
    photo = { map, metres, strength: 1, neutral: new THREE.Color(1, 1, 1) };
  }
  const material = plain({ look: id, own, photo, roughness, metalness, glass });
  return { material, metres: photo ? metres : null };
}

/** What Blender reads is in `userData`: see `real` in blender_scene.txt. */
function plain({
  look,
  own,
  photo,
  roughness = 0.8,
  metalness = 0,
  glass = false,
  frosted = false,
}: {
  look: string;
  own: THREE.Color;
  photo?: Photo;
  roughness?: number;
  metalness?: number;
  glass?: boolean;
  frosted?: boolean;
}) {
  const material = new THREE.MeshStandardMaterial({ color: own, roughness, metalness });
  material.side = THREE.DoubleSide;
  if (photo) {
    material.map = photo.map.clone();
    material.map.wrapS = material.map.wrapT = THREE.RepeatWrapping;
    material.map.userData = { mimeType: "image/jpeg" };
  }
  material.userData = {
    look,
    own: own.toArray(),
    glass,
    frosted,
    roughness,
    metalness,
    strength: photo?.strength ?? 0,
    neutral: photo?.neutral.toArray() ?? [1, 1, 1],
  };
  return material;
}

const UP = new THREE.Vector3(0, 1, 0);
const [along, down] = [new THREE.Vector3(), new THREE.Vector3()];

/** The same as `photograph` in materials.ts: along the face, and down its slope. */
function laid(point: THREE.Vector3, normal: THREE.Vector3, metres: number): [number, number] {
  if (Math.abs(normal.y) > 0.99) return [point.x / metres, point.z / metres];
  along.crossVectors(UP, normal).normalize();
  down.crossVectors(normal, along);
  return [point.dot(along) / metres, point.dot(down) / metres];
}
