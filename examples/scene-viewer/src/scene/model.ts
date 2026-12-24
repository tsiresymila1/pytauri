// The meshes of a .glb: from the library, or from a file of the user, read by Python.
import * as THREE from "three/webgpu";
import { convertFileSrc } from "pytauri-next";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import * as api from "../client/apiClient";
import { FILE, modelOf } from "./library";
import { isPlant, plantMeshes } from "./plants";
import { isStreet, streetMeshes } from "./streets";
import { isLamp, isShape, lampMeshes, shapeGeometry } from "./shapes";

const MAX_FACES = 60_000; // for an object: it may be there a hundred times

export async function loadModel(kind: string): Promise<THREE.Mesh[]> {
  if (isLamp(kind)) return lampMeshes(kind);
  if (isStreet(kind)) return streetMeshes(kind);
  if (isPlant(kind)) return plantMeshes(kind);
  if (isShape(kind)) return [new THREE.Mesh(shapeGeometry(kind), new THREE.MeshStandardMaterial())];
  const mine = kind.startsWith(FILE);
  const { scene } = await new GLTFLoader().loadAsync(mine ? await convert(kind) : modelOf(kind));
  scene.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(scene);
  const foot = box.getCenter(new THREE.Vector3()).setY(box.min.y);
  const meshes: THREE.Mesh[] = [];
  scene.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.geometry.applyMatrix4(o.matrixWorld);
    if (mine) o.geometry.translate(-foot.x, -foot.y, -foot.z); // it may stand anywhere
    if (!o.geometry.getAttribute("normal")) o.geometry.computeVertexNormals();
    meshes.push(o);
  });
  return meshes;
}

async function convert(kind: string) {
  const { path } = await api.sceneOpen({ path: kind.slice(FILE.length), max_faces: MAX_FACES });
  return convertFileSrc(path);
}
