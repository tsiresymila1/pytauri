// The dials behind the steering wheel. The faces are painted once; the needles turn in the
// shader, so nothing is sent to the GPU while driving.
import * as THREE from "three/webgpu";
import {
  color,
  mix,
  positionGeometry,
  smoothstep,
  step,
  texture,
  uniform,
  vec2,
  vec3,
} from "three/tsl";
import type { Node } from "three/webgpu";

const PIXELS = [1024, 316] as const;
const RATIO = PIXELS[0] / PIXELS[1];
const [FIRST, SWEEP] = [225, 270]; // degrees: where a needle starts, how far it goes
const RADIUS = 0.42; // in heights of the picture
const SPEED = { x: 0.23 * RATIO, max: 240, every: 40 };
const ENGINE = { x: 0.77 * RATIO, max: 8, every: 1, red: 7 };

export class Dials {
  readonly material: THREE.MeshBasicNodeMaterial;
  private readonly speed = uniform(0); // shares of each dial
  private readonly rpm = uniform(0);

  constructor(geometry: THREE.BufferGeometry) {
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox!;
    const { x, y } = positionGeometry;
    // the driver sees x going to the left
    const across = x.sub(max.x).div(min.x - max.x);
    const up = y.sub(min.y).div(max.y - min.y);
    const at = vec2(across.mul(RATIO), up); // in heights of the picture
    const face = texture(paintFaces(), vec2(across, up)).rgb;
    const needles = needle(at, SPEED.x, this.speed).max(needle(at, ENGINE.x, this.rpm));
    this.material = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, fog: false });
    this.material.colorNode = mix(face, color(0xffc331).mul(1.6), needles).add(vec3(0.004));
  }

  update(speed: number, rpm: number) {
    this.speed.value = Math.min(1, (speed * 3.6) / SPEED.max);
    this.rpm.value = Math.min(1, rpm / 1000 / ENGINE.max);
  }
}

/** 1 on the needle or on its axle. */
function needle(at: Node<"vec2">, x: number, share: Node<"float">): Node<"float"> {
  const angle = share
    .mul(-SWEEP)
    .add(FIRST)
    .mul(Math.PI / 180);
  const from = at.sub(vec2(x, 0.5));
  const along = from.x.mul(angle.cos()).add(from.y.mul(angle.sin()));
  const aside = from.y.mul(angle.cos()).sub(from.x.mul(angle.sin())).abs();
  const width = along.mul(-0.018).add(0.012);
  const hand = smoothstep(width.add(0.005), width, aside)
    .mul(step(0, along))
    .mul(step(along, RADIUS * 0.86));
  return hand.max(smoothstep(0.05, 0.045, from.length()));
}

function paintFaces() {
  const canvas = Object.assign(document.createElement("canvas"), {
    width: PIXELS[0],
    height: PIXELS[1],
  });
  const c = canvas.getContext("2d")!;
  c.fillStyle = "#06080a";
  c.fillRect(0, 0, ...PIXELS);
  paintFace(c, SPEED.x, SPEED.max, SPEED.every, "km/h");
  paintFace(c, ENGINE.x, ENGINE.max, ENGINE.every, "x1000 rpm", ENGINE.red);
  const picture = new THREE.CanvasTexture(canvas);
  picture.colorSpace = THREE.SRGBColorSpace;
  picture.anisotropy = 4;
  return picture;
}

function paintFace(
  c: CanvasRenderingContext2D,
  x: number,
  max: number,
  every: number,
  unit: string,
  red = Infinity,
) {
  const h = PIXELS[1];
  const [cx, cy, r] = [x * h, h / 2, RADIUS * h];
  const angle = (value: number) => (-(FIRST - (value / max) * SWEEP) * Math.PI) / 180;
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.lineCap = "round";
  c.strokeStyle = "#2f6ea8";
  c.lineWidth = 5;
  c.beginPath();
  c.arc(cx, cy, r + 5, angle(0), angle(max));
  c.stroke();
  for (let value = 0; value <= max + 0.001; value += every / 4) {
    const main = Math.abs(value / every - Math.round(value / every)) < 0.01;
    const [cos, sin] = [Math.cos(angle(value)), Math.sin(angle(value))];
    c.strokeStyle = value >= red ? "#ff4a35" : "#e8eef2";
    c.lineWidth = main ? 4 : 2;
    c.beginPath();
    c.moveTo(cx + cos * r * (main ? 0.86 : 0.92), cy + sin * r * (main ? 0.86 : 0.92));
    c.lineTo(cx + cos * r * 0.97, cy + sin * r * 0.97);
    c.stroke();
    if (!main) continue;
    c.fillStyle = value >= red ? "#ff4a35" : "#f2f6f8";
    c.font = "600 25px system-ui, sans-serif";
    c.fillText(String(Math.round(value)), cx + cos * r * 0.69, cy + sin * r * 0.69);
  }
  c.fillStyle = "#9fb0bd";
  c.font = "500 17px system-ui, sans-serif";
  c.fillText(unit, cx, cy + r * 0.45);
}
