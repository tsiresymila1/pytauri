// The screen in the middle of the dashboard: the road seen from above, and the car on it.
import * as THREE from "three/webgpu";
import { color, mix, positionGeometry, smoothstep, texture, uniform, vec2, vec3 } from "three/tsl";
import { inTown, type Track } from "../../sim/track";

const PIXELS = [512, 256] as const;
const RATIO = PIXELS[0] / PIXELS[1];

export class MapScreen {
  readonly material: THREE.MeshBasicNodeMaterial;
  private readonly canvas = Object.assign(document.createElement("canvas"), {
    width: PIXELS[0],
    height: PIXELS[1],
  });
  private readonly picture = new THREE.CanvasTexture(this.canvas);
  private readonly car = uniform(new THREE.Vector2());
  private place = (_x: number, _z: number): [number, number] => [0, 0];

  constructor(geometry: THREE.BufferGeometry) {
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox!;
    const { x, y } = positionGeometry;
    const at = vec2(x.sub(max.x).div(min.x - max.x), y.sub(min.y).div(max.y - min.y));
    this.picture.colorSpace = THREE.SRGBColorSpace;
    const near = at.sub(this.car).mul(vec2(RATIO, 1)).length();
    const dot = smoothstep(0.034, 0.028, near);
    const ring = smoothstep(0.05, 0.044, near);
    const map = texture(this.picture, at).rgb;
    this.material = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, fog: false });
    this.material.colorNode = mix(mix(map, vec3(0.9), ring), color(0xffc331), dot);
  }

  /** Paint another road, turned to fill the screen. */
  setTrack(track: Track) {
    const c = this.canvas.getContext("2d")!;
    const [w, h] = PIXELS;
    const points = Array.from({ length: track.n }, (_, i) => [
      track.road[i * 3],
      track.road[i * 3 + 2],
    ]);
    const [xs, zs] = [points.map((p) => p[0]), points.map((p) => p[1])];
    const [x0, x1, z0, z1] = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)];
    const scale = Math.min((w - 60) / (x1 - x0), (h - 60) / (z1 - z0));
    const [cx, cz] = [(x0 + x1) / 2, (z0 + z1) / 2];
    const pixel = (x: number, z: number): [number, number] => [
      w / 2 - (x - cx) * scale,
      h / 2 - (z - cz) * scale,
    ];
    this.place = (x, z) => {
      const [px, py] = pixel(x, z);
      return [px / w, 1 - py / h];
    };
    c.fillStyle = "#0d1a26";
    c.fillRect(0, 0, w, h);
    c.lineJoin = c.lineCap = "round";
    const draw = (keep: (i: number) => boolean, style: string, width: number) => {
      c.strokeStyle = style;
      c.lineWidth = width;
      c.beginPath();
      points.forEach(([x, z], i) => {
        if (!keep(i)) return;
        const next = points[(i + 1) % track.n];
        c.moveTo(...pixel(x, z));
        c.lineTo(...pixel(next[0], next[1]));
      });
      c.stroke();
    };
    draw(() => true, "#2b4a66", 13);
    draw(() => true, "#dfe9f0", 5);
    draw((i) => inTown(track, i), "#ffc331", 5);
    this.picture.needsUpdate = true;
  }

  update(x: number, z: number) {
    this.car.value.set(...this.place(x, z));
  }
}
