// The two boards at the entrances of the town: its name, and the speed limit.
import * as THREE from "three/webgpu";
import { besideRoad, RAIL, type Track } from "../../sim/track";

const NAME = "Tauripy";
const LIMIT = "50";

export function buildSigns(track: Track): THREE.Group[] {
  const face = new THREE.MeshStandardNodeMaterial({ map: picture(), roughness: 0.5 });
  const metal = new THREE.MeshStandardNodeMaterial({
    color: 0x777b7e,
    roughness: 0.5,
    metalness: 0.7,
  });
  const { start, points } = track.town;
  return [
    [start, 1],
    [start + points - 1, -1],
  ].map(([point, way]) => {
    const sign = new THREE.Group();
    const board = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 2.4), face);
    board.position.set(0, 2.5, 0.06);
    const back = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.4, 0.05), metal);
    back.position.y = 2.5;
    sign.add(board, back);
    for (const x of [-0.8, 0.8]) {
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 3.6), metal);
      pole.position.set(x, 1.6, -0.06);
      sign.add(pole);
    }
    sign.position.set(...besideRoad(track, point, -way * (RAIL + 2), 0));
    const k = point * 3;
    sign.rotation.y = Math.atan2(-track.tangent[k] * way, -track.tangent[k + 2] * way);
    sign.traverse((o) => (o.castShadow = true));
    return sign;
  });
}

function picture() {
  const size = 512;
  const canvas = Object.assign(document.createElement("canvas"), { width: size, height: size });
  const c = canvas.getContext("2d")!;
  c.fillStyle = "#f4f4f0";
  c.fillRect(0, 0, size, size);
  c.strokeStyle = "#306998";
  c.lineWidth = 14;
  c.strokeRect(12, 12, size - 24, size - 24);
  c.fillStyle = "#1b1d1f";
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.font = "700 104px system-ui, sans-serif";
  c.fillText(NAME, size / 2, 112);
  c.beginPath();
  c.arc(size / 2, 335, 118, 0, Math.PI * 2);
  c.fillStyle = "#ffffff";
  c.fill();
  c.strokeStyle = "#c8102e";
  c.lineWidth = 32;
  c.stroke();
  c.fillStyle = "#1b1d1f";
  c.font = "700 124px system-ui, sans-serif";
  c.fillText(LIMIT, size / 2, 342);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}
