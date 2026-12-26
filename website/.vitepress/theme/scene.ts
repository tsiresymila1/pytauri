// The hero: one pile of blocks becomes the same app on a computer, an Android phone and an
// iPhone: a sidebar on a computer, tabs on a phone, like the apps of `pytauri-next new`.
// The app is Helio, the energy of a solar house: the sun is yellow, the house is blue.
// Loaded after the page (three.js is a separate chunk), paused when nobody looks.
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export type Platform = "macos" | "windows" | "linux" | "android" | "ios";
type Draw = (c: CanvasRenderingContext2D, w: number, h: number) => void;

const BLUE = "#5fb0f2", YELLOW = "#ffd43b";
const PAGE = "#06080d", CARD = "#101623", BAR = "#0a0f19", RAISED = "#1d283c", TRACK = "#262f41";
const TEXT = "#f2f5fa", QUIET = "#8c97ab";
const PX = 210; // texture pixels per unit

// in a 24 x 24 box: today, history, devices, settings
const ICONS = [
  "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5",
  "M4 20V11M10 20V4M16 20v-7M21 20H3",
  "M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5",
  "M4 7h8M18 7h2M4 17h2M12 17h8M15 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6M9 14a3 3 0 1 0 0 6 3 3 0 0 0 0-6",
];
const PAGES = ["Today", "History", "Devices", "Settings"];
const DEVICES: [string, string, boolean][] = [["Car charger", "2.1 kW", true], ["Heat pump", "0.9 kW", true], ["Pool", "Off", false]];
const WEEK: [string, number, number][] = [["M", 0.62, 0.4], ["T", 0.78, 0.46], ["W", 0.45, 0.5], ["T", 0.9, 0.42], ["F", 0.7, 0.55], ["S", 1, 0.6], ["S", 0.84, 0.48]];

// a day, from 0 to 1: what the roof gives, what the house takes
const sun = (t: number) => Math.max(0, Math.sin(((t - 0.22) / 0.6) * Math.PI)) ** 1.35 * 0.92 * (t > 0.22 && t < 0.82 ? 1 : 0);
const house = (t: number) => 0.16 + 0.24 * Math.exp(-(((t - 0.31) / 0.055) ** 2)) + 0.42 * Math.exp(-(((t - 0.8) / 0.075) ** 2)) + 0.07 * Math.sin(t * 19);

const outBack = (t: number) => 1 + 2.1 * (t - 1) ** 3 + 1.1 * (t - 1) ** 2;
const clamp = (t: number) => Math.min(1, Math.max(0, t));

function slab(w: number, h: number, d: number, r: number, bevel = 0.012) {
  const s = new THREE.Shape(), x = w / 2 - bevel, y = h / 2 - bevel;
  r = Math.min(r, x, y);
  s.moveTo(-x + r, -y);
  s.lineTo(x - r, -y).absarc(x - r, -y + r, r, -Math.PI / 2, 0, false);
  s.lineTo(x, y - r).absarc(x - r, y - r, r, 0, Math.PI / 2, false);
  s.lineTo(-x + r, y).absarc(-x + r, y - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(-x, -y + r).absarc(-x + r, -y + r, r, Math.PI, 1.5 * Math.PI, false);
  return new THREE.ExtrudeGeometry(s, { depth: d, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2, curveSegments: 10 });
}

export async function mount(canvas: HTMLCanvasElement, onReady: () => void) {
  await document.fonts.load("600 30px 'Geist Variable'").catch(() => {});
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.34;
  pmrem.dispose();
  const camera = new THREE.PerspectiveCamera(26, 1, 1, 80);
  const key = new THREE.DirectionalLight("#ffffff", 1.15);
  key.position.set(-4, 7, 9);
  const rimBlue = new THREE.PointLight("#5a9fd4", 60, 18), rimYellow = new THREE.PointLight(YELLOW, 45, 18);
  rimBlue.position.set(-7, 2, -2);
  rimYellow.position.set(7, 1.5, -2);
  scene.add(key, rimBlue, rimYellow);

  const world = new THREE.Group();
  scene.add(world);
  const metal = new THREE.MeshStandardMaterial({ color: "#6f7888", metalness: 0.95, roughness: 0.3 });
  const glass = new THREE.MeshLambertMaterial({ color: "#030406" });

  // --- the blocks -----------------------------------------------------------

  interface Block { group: THREE.Group; home: THREE.Vector3; delay: number; from: THREE.Vector3; spin: number }
  const blocks: Block[] = [];
  interface Device { group: THREE.Group; screen: THREE.Group; focus: number; wanted: number; base: THREE.Vector3; turn: number }

  function face(w: number, h: number, draw: Draw) {
    const c = document.createElement("canvas");
    c.width = Math.round(w * PX);
    c.height = Math.round(h * PX);
    const ctx = c.getContext("2d")!;
    ctx.scale(PX, PX);
    draw(ctx, w, h);
    const map = new THREE.CanvasTexture(c);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 8;
    return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map, transparent: true, toneMapped: false, depthWrite: false }));
  }

  function block(d: Device, x: number, y: number, w: number, h: number, z: number, color: string, r: number, draw?: Draw) {
    const group = new THREE.Group();
    const body = new THREE.Mesh(slab(w, h, 0.05, r), color === PAGE || color === BAR
      ? new THREE.MeshLambertMaterial({ color, emissive: color, emissiveIntensity: 0.6 }) // no reflection: black stays black
      : new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.1, emissive: color, emissiveIntensity: 0.6 }));
    group.add(body);
    if (draw) {
      const f = face(w, h, draw);
      f.position.z = 0.068;
      group.add(f);
    }
    d.screen.add(group);
    const n = blocks.length;
    blocks.push({ group, home: new THREE.Vector3(x, y, z), delay: 0, from: new THREE.Vector3(), spin: ((n * 7) % 5) - 2 });
    return group;
  }

  const text = (s: string, size: number, color: string, x: number, align: CanvasTextAlign = "left", weight = 600): Draw => (c, w, h) => {
    c.fillStyle = color;
    c.textAlign = align;
    c.textBaseline = "middle";
    c.font = `${weight} ${size}px "Geist Variable", system-ui, sans-serif`;
    c.fillText(s, align === "center" ? w / 2 : x, h / 2 + size * 0.04);
  };
  const icon = (c: CanvasRenderingContext2D, i: number, x: number, y: number, size: number, color: string) => {
    c.save();
    c.translate(x, y);
    c.scale(size / 24, size / 24);
    c.strokeStyle = color;
    c.lineWidth = 2.2;
    c.lineCap = c.lineJoin = "round";
    c.stroke(new Path2D(ICONS[i]));
    c.restore();
  };
  const all = (...draws: Draw[]): Draw => (c, w, h) => draws.forEach((d) => { c.save(); d(c, w, h); c.restore(); });
  const put = (s: string, x: number, y: number, size: number, color = TEXT, weight = 500, align: CanvasTextAlign = "left"): Draw => (c) => {
    c.fillStyle = color;
    c.textAlign = align;
    c.textBaseline = "alphabetic";
    c.font = `${weight} ${size}px "Geist Variable", system-ui, sans-serif`;
    c.fillText(s, x, y);
  };
  /** The light on the edge of a card, stronger at the top. */
  const edge = (r: number): Draw => (c, w, h) => {
    const g = c.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, "rgba(190,215,255,.30)");
    g.addColorStop(0.5, "rgba(190,215,255,.07)");
    g.addColorStop(1, "rgba(190,215,255,.03)");
    c.strokeStyle = g;
    c.lineWidth = 0.012;
    c.beginPath();
    c.roundRect(0.012, 0.012, w - 0.024, h - 0.024, r);
    c.stroke();
  };
  const dot = (x: number, y: number, color: string): Draw => (c) => {
    c.fillStyle = color;
    c.beginPath();
    c.arc(x, y, 0.032, 0, 7);
    c.fill();
  };
  const glow = (color: string) => new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.62, roughness: 0.35 });
  const yellow = glow(YELLOW), blue = glow(BLUE), track = new THREE.MeshStandardMaterial({ color: TRACK, roughness: 0.6, emissive: TRACK, emissiveIntensity: 0.4 });

  /** The curves of the day: their shadow of color on the card, their line in relief over it. */
  function day(card: THREE.Group, w: number, h: number, dy: number, thick: number) {
    const x = (t: number) => (t - 0.5) * w, y = (v: number) => dy - h / 2 + v * h;
    for (const [f, m] of [[house, blue], [sun, yellow]] as const) {
      const points = Array.from({ length: 70 }, (_, i) => new THREE.Vector3(x(i / 69), y(f(i / 69)), m === blue ? 0.1 : 0.14));
      card.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 180, thick, 8), m));
    }
    const now = new THREE.Mesh(new THREE.SphereGeometry(thick * 3.4, 20, 14), new THREE.MeshBasicMaterial({ color: "#ffffff" }));
    now.position.set(x(0.56), y(sun(0.56)), 0.15);
    card.add(now);
  }
  const shade = (w: number, h: number, dy: number): Draw => (c, W, H) => {
    c.translate(W / 2 - w / 2, H / 2 - dy + h / 2);
    c.strokeStyle = "rgba(160,185,225,.10)";
    c.lineWidth = 0.008;
    for (let i = 0; i < 4; i++) { c.beginPath(); c.moveTo(0, (-i * h) / 3); c.lineTo(w, (-i * h) / 3); c.stroke(); }
    for (const [f, rgb] of [[house, "95,176,242"], [sun, "255,212,59"]] as const) {
      const g = c.createLinearGradient(0, -h, 0, 0);
      g.addColorStop(0, `rgba(${rgb},.42)`);
      g.addColorStop(1, `rgba(${rgb},0)`);
      c.fillStyle = g;
      c.beginPath();
      c.moveTo(0, 0);
      for (let i = 0; i <= 90; i++) c.lineTo((i / 90) * w, -f(i / 90) * h);
      c.lineTo(w, 0);
      c.fill();
    }
  };
  /** Two rings, like our logo: a share of a turn each, from the top. */
  function gauge(card: THREE.Group, x: number, y: number, r: number, thick: number) {
    for (const [radius, share, m] of [[r, 0.82, yellow], [r - thick * 2.9, 0.58, blue]] as const) {
      const back = new THREE.Mesh(new THREE.TorusGeometry(radius, thick * 0.72, 10, 90), track);
      const arc = share * Math.PI * 2, front = new THREE.Mesh(new THREE.TorusGeometry(radius, thick, 14, 110, arc), m);
      back.position.set(x, y, 0.08);
      front.position.set(x, y, 0.12);
      front.rotation.z = Math.PI / 2 - arc;
      card.add(back, front);
      for (const a of [Math.PI / 2, Math.PI / 2 - arc]) {
        const cap = new THREE.Mesh(new THREE.SphereGeometry(thick, 14, 10), m);
        cap.position.set(x + Math.cos(a) * radius, y + Math.sin(a) * radius, 0.12);
        card.add(cap);
      }
    }
  }
  /** The week: a bar of sun and a bar of house for each day. */
  function week(card: THREE.Group, w: number, h: number, y: number, bar: number) {
    WEEK.forEach(([, a, b], i) => {
      const x = ((i + 0.5) / 7 - 0.5) * w;
      for (const [v, m, dx] of [[a, yellow, -bar * 0.62], [b, blue, bar * 0.62]] as const) {
        const mesh = new THREE.Mesh(slab(bar, v * h, 0.09, bar * 0.45), m);
        mesh.position.set(x + dx, y + (v * h) / 2, 0.06);
        card.add(mesh);
      }
    });
  }
  const days = (w: number, y: number, size: number): Draw => (c, W, H) =>
    WEEK.forEach(([name], i) => put(name, W / 2 + ((i + 0.5) / 7 - 0.5) * w, y, size, i === 5 ? TEXT : QUIET, 500, "center")(c, W, H));
  const line = (i: number, size: number, r: number): Draw => (c, w, h) => {
    const [name, power, on] = DEVICES[i], y = h / 2 + size * 0.35;
    edge(r)(c, w, h);
    put(name, size * 1.1, y, size, TEXT, 500)(c, w, h);
    put(power, w - size * 4.1, y, size * 0.9, on ? QUIET : "#5d677a", 400, "right")(c, w, h);
    const tw = size * 2.3, th = size * 1.3, x = w - size * 1 - tw, ty = (h - th) / 2;
    c.fillStyle = on ? BLUE : TRACK;
    c.beginPath();
    c.roundRect(x, ty, tw, th, th / 2);
    c.fill();
    c.fillStyle = on ? "#ffffff" : QUIET;
    c.beginPath();
    c.arc(on ? x + tw - th / 2 : x + th / 2, h / 2, th * 0.38, 0, 7);
    c.fill();
  };
  const mark = (x: number, y: number, r: number): Draw => (c) => { // our logo
    c.lineWidth = r * 0.42;
    for (const [dx, color] of [[-0.5, BLUE], [0.5, YELLOW]] as const) {
      c.strokeStyle = color;
      c.beginPath();
      c.arc(x + dx * r, y + dx * r, r * 0.72, 0, 7);
      c.stroke();
    }
  };

  function device(x: number, y: number, z: number, turn: number): Device {
    const group = new THREE.Group(), screen = new THREE.Group();
    group.position.set(x, y, z);
    group.rotation.y = turn;
    group.add(screen);
    world.add(group);
    return { group, screen, focus: 0, wanted: 0, base: new THREE.Vector3(x, y, z), turn };
  }

  // --- the computer -----------------------------------------------------------

  const computer = device(0, 0.35, 0, 0);
  const lid = new THREE.Mesh(slab(6.7, 4.3, 0.1, 0.2), metal);
  lid.position.z = -0.14;
  const panel = new THREE.Mesh(slab(6.5, 4.1, 0.01, 0.14, 0.004), glass);
  panel.position.z = -0.015;
  const base = new THREE.Group();
  base.position.set(0, -2.16, -0.1);
  base.rotation.x = -Math.PI / 2 + 0.06;
  const deck = new THREE.Mesh(slab(6.8, 2.7, 0.13, 0.24), metal);
  deck.position.set(0, -1.35, -0.14);
  base.add(deck);
  const keys = new THREE.InstancedMesh(slab(0.35, 0.24, 0.02, 0.05, 0.006), new THREE.MeshStandardMaterial({ color: "#11141b", roughness: 0.7 }), 13 * 5);
  const at = new THREE.Matrix4();
  for (let i = 0; i < 13 * 5; i++) keys.setMatrixAt(i, at.makeTranslation(((i % 13) - 6) * 0.42, -0.3 - Math.floor(i / 13) * 0.3, 0.015));
  const pad = new THREE.Mesh(slab(1.9, 0.75, 0.01, 0.08, 0.004), new THREE.MeshStandardMaterial({ color: "#767f8e", metalness: 0.9, roughness: 0.4 }));
  pad.position.set(0, -2.15, 0.004);
  base.add(keys, pad);
  computer.group.add(lid, panel, base);

  block(computer, 0, 0, 5.98, 3.62, 0.04, PAGE, 0.12, edge(0.1));
  block(computer, 0, 1.655, 5.98, 0.31, 0.1, BAR, 0.1, text("Helio", 0.125, QUIET, 0, "center", 500));
  block(computer, -2.36, -0.17, 1.12, 3.14, 0.1, BAR, 0.1, all(edge(0.09), mark(0.24, 0.28, 0.085), put("Helio", 0.42, 0.335, 0.165, TEXT, 650)));
  PAGES.forEach((name, i) =>
    block(computer, -2.36, 0.82 - i * 0.35, 0.98, 0.29, i ? 0.17 : 0.22, i ? BAR : RAISED, 0.08, (c, w, h) => {
      if (!i) edge(0.07)(c, w, h);
      icon(c, i, 0.09, h / 2 - 0.075, 0.15, i ? QUIET : YELLOW);
      text(name, 0.13, i ? QUIET : TEXT, 0.32, "left", 500)(c, w, h);
    }));
  block(computer, -2.36, -1.36, 0.98, 0.54, 0.2, RAISED, 0.09, all(edge(0.08), put("Battery", 0.1, 0.19, 0.105, QUIET), put("94%", 0.1, 0.42, 0.2, TEXT, 600), dot(0.86, 0.15, "#4cd38a")));

  block(computer, -0.68, 1.2, 1.9, 0.42, 0.08, PAGE, 0.05, all(put("Hello, Ada", 0.02, 0.2, 0.2, TEXT, 600), put("Sunny until 19:30", 0.02, 0.38, 0.115, QUIET, 400)));
  block(computer, 2.17, 1.23, 1.32, 0.28, 0.16, CARD, 0.08, all(edge(0.07), (c) => { c.fillStyle = TRACK; c.beginPath(); c.roundRect(0.03, 0.03, 0.42, 0.22, 0.06); c.fill(); },
    put("Day", 0.24, 0.18, 0.11, TEXT, 600, "center"), put("Week", 0.66, 0.18, 0.11, QUIET, 500, "center"), put("Month", 1.07, 0.18, 0.11, QUIET, 500, "center")));

  const chart = block(computer, 0.6, 0.25, 4.46, 1.5, 0.14, CARD, 0.12, all(edge(0.11),
    dot(0.18, 0.17, YELLOW), put("Sun", 0.26, 0.21, 0.115, TEXT), dot(0.66, 0.17, BLUE), put("House", 0.74, 0.21, 0.115, TEXT),
    shade(4.1, 0.92, -0.06), ...["00", "06", "12", "18", "24"].map((t, i) => put(t, 0.18 + i * 1.025, 1.41, 0.09, QUIET, 400, "center"))));
  day(chart, 4.1, 0.92, -0.06, 0.017);
  block(computer, 1.4, 0.78, 0.82, 0.38, 0.46, RAISED, 0.09, all(edge(0.08), put("4.8 kW", 0.1, 0.21, 0.165, TEXT, 650), put("Now, on the roof", 0.1, 0.32, 0.078, QUIET, 400)));

  const share = block(computer, -0.99, -1.14, 1.28, 1.14, 0.16, CARD, 0.12, all(edge(0.11), put("82%", 0.64, 0.6, 0.21, TEXT, 650, "center"), put("own energy", 0.64, 0.72, 0.082, QUIET, 400, "center")));
  gauge(share, 0, 0, 0.44, 0.036);
  const bars = block(computer, 0.52, -1.14, 1.58, 1.14, 0.16, CARD, 0.12, all(edge(0.11), put("This week", 0.12, 0.2, 0.11, QUIET), put("186 kWh", 1.46, 0.2, 0.11, TEXT, 600, "right"), days(1.4, 1.05, 0.085)));
  week(bars, 1.4, 0.6, -0.35, 0.058);
  DEVICES.forEach((_, i) => block(computer, 2.1, -0.75 - i * 0.39, 1.46, 0.35, 0.2, CARD, 0.09, line(i, 0.11, 0.08)));

  // the buttons of the window: the only thing that differs from one computer to another
  const chrome: Partial<Record<Platform, THREE.Group>> = {};
  const buttons = (p: Platform, draw: Draw) => {
    const g = new THREE.Group(), f = face(5.98, 0.31, draw);
    f.position.set(0, 0, 0.072);
    g.add(f);
    blocks[1].group.add(g);
    g.visible = p === "macos";
    chrome[p] = g;
  };
  buttons("macos", (c, _w, h) => ["#ff5f57", "#febc2e", "#28c840"].forEach((color, i) => {
    c.fillStyle = color;
    c.beginPath();
    c.arc(0.18 + i * 0.17, h / 2, 0.05, 0, 7);
    c.fill();
  }));
  buttons("windows", (c, w, h) => {
    c.strokeStyle = TEXT;
    c.lineWidth = 0.014;
    const y = h / 2, s = 0.05;
    c.beginPath();
    c.moveTo(w - 1.05 - s, y); c.lineTo(w - 1.05 + s, y);
    c.rect(w - 0.63 - s, y - s, 2 * s, 2 * s);
    c.moveTo(w - 0.22 - s, y - s); c.lineTo(w - 0.22 + s, y + s);
    c.moveTo(w - 0.22 + s, y - s); c.lineTo(w - 0.22 - s, y + s);
    c.stroke();
  });
  buttons("linux", (c, w, h) => {
    const y = h / 2, x = w - 0.22, s = 0.032;
    c.fillStyle = TRACK;
    c.beginPath();
    c.arc(x, y, 0.09, 0, 7);
    c.fill();
    c.strokeStyle = TEXT;
    c.lineWidth = 0.016;
    c.beginPath();
    c.moveTo(x - s, y - s); c.lineTo(x + s, y + s);
    c.moveTo(x + s, y - s); c.lineTo(x - s, y + s);
    c.stroke();
  });

  // --- the phones -------------------------------------------------------------

  function phone(d: Device, android: boolean) {
    const w = 1.86, h = 3.86, r = android ? 0.24 : 0.32;
    const body = new THREE.Mesh(slab(w + 0.12, h + 0.12, 0.16, r + 0.04, 0.03), metal);
    body.position.z = -0.21;
    const front = new THREE.Mesh(slab(w + 0.04, h + 0.04, 0.01, r, 0.004), glass);
    front.position.z = -0.01;
    d.group.add(body, front);
    block(d, 0, 0, w - 0.05, h - 0.05, 0.02, PAGE, r - 0.04, all((c, W) => {
      const g = c.createRadialGradient(W / 2, 1.2, 0, W / 2, 1.2, 1.5); // the sun, far behind
      g.addColorStop(0, android ? "rgba(95,176,242,.20)" : "rgba(255,212,59,.17)");
      g.addColorStop(1, "rgba(0,0,0,0)");
      c.fillStyle = g;
      c.fillRect(0.1, 0.1, W - 0.2, 3);
      c.fillStyle = "#000";
      c.beginPath();
      if (android) c.arc(W / 2, 0.17, 0.055, 0, 7);
      else c.roundRect(W / 2 - 0.26, 0.1, 0.52, 0.15, 0.075);
      c.fill();
    }, put("13:26", 0.2, 0.215, 0.11, TEXT, 600)));

    if (android) { // the page History
      block(d, 0, 1.33, 1.6, 0.42, 0.07, PAGE, 0.04, all(put("History", 0.02, 0.2, 0.22, TEXT, 650), put("186 kWh this week", 0.02, 0.37, 0.108, QUIET, 400)));
      const bars = block(d, 0, 0.48, 1.62, 1.16, 0.14, CARD, 0.14, all(edge(0.13), dot(0.15, 0.17, YELLOW), put("Sun", 0.22, 0.205, 0.1, TEXT), dot(0.53, 0.17, BLUE), put("House", 0.6, 0.205, 0.1, TEXT), days(1.42, 1.07, 0.09)));
      week(bars, 1.42, 0.62, -0.35, 0.062);
      block(d, -0.42, -0.4, 0.78, 0.5, 0.18, CARD, 0.12, all(edge(0.11), put("Sold", 0.11, 0.18, 0.1, QUIET), put("41 kWh", 0.11, 0.38, 0.155, YELLOW, 650)));
      block(d, 0.42, -0.4, 0.78, 0.5, 0.18, CARD, 0.12, all(edge(0.11), put("Bought", 0.11, 0.18, 0.1, QUIET), put("7 kWh", 0.11, 0.38, 0.155, BLUE, 650)));
      block(d, 0, -0.98, 1.62, 0.5, 0.14, CARD, 0.12, all(edge(0.11), put("Best day", 0.13, 0.2, 0.1, QUIET), put("Saturday, 34 kWh", 0.13, 0.37, 0.13, TEXT, 600)));
    } else { // the page Today
      const rings = block(d, 0, 0.82, 1.62, 1.5, 0.1, PAGE, 0.14, all(put("4.8", 0.81, 0.79, 0.36, TEXT, 650, "center"), put("kW now", 0.81, 0.95, 0.105, QUIET, 500, "center")));
      gauge(rings, 0, 0, 0.66, 0.05);
      const small = block(d, 0, -0.32, 1.62, 0.7, 0.16, CARD, 0.14, all(edge(0.13), put("Sunny until 19:30", 0.13, 0.19, 0.1, TEXT), shade(1.38, 0.36, -0.1)));
      day(small, 1.38, 0.36, -0.1, 0.013);
      [0, 1].forEach((i) => block(d, 0, -0.86 - i * 0.36, 1.62, 0.32, 0.16, CARD, 0.1, line(i, 0.105, 0.09)));
    }
    const active = android ? 1 : 0;
    block(d, 0, -1.62, 1.66, 0.4, 0.2, "#121929", 0.19, edge(0.18));
    PAGES.forEach((_, i) =>
      block(d, (i - 1.5) * 0.4, -1.62, 0.36, 0.3, 0.29, i === active ? RAISED : "#121929", 0.14, (c, W, H) => {
        if (i === active) edge(0.13)(c, W, H);
        icon(c, i, W / 2 - 0.08, H / 2 - 0.08, 0.16, i === active ? YELLOW : QUIET);
      }));
  }
  const android = device(-4.4, -0.45, 1.3, 0.34), iphone = device(4.4, -0.45, 1.3, -0.34);
  phone(android, true);
  phone(iphone, false);
  const devices = [computer, android, iphone];

  // --- the two rings of the logo ------------------------------------------------

  const rings = [["#5a9fd4", -0.1, 0], [YELLOW, 0.1, Math.PI]].map(([color, tilt, phase]) => {
    const m = new THREE.ShaderMaterial({
      depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
      uniforms: { color: { value: new THREE.Color(color as string) }, head: { value: phase as number } },
      vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: `uniform vec3 color; uniform float head; varying vec2 vUv;
        void main(){ float tail = fract(head / 6.2831853 - vUv.x); float f = pow(1. - tail, 3.);
        gl_FragColor = vec4(color * (.35 + 1.6 * f), .16 + .84 * f); }`,
    });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(6.6, 0.026, 8, 220), m);
    ring.rotation.set(Math.PI / 2 + 0.14, tilt as number, 0);
    ring.position.set(0, -0.2, -0.9); // drawn first: always behind the devices
    ring.renderOrder = -1;
    world.add(ring);
    return { m, phase: phase as number };
  });

  // --- before: one pile, in the middle -------------------------------------------

  world.updateMatrixWorld(true);
  const order = [...blocks.keys()].sort((a, b) => ((a * 13) % 17) - ((b * 13) % 17));
  blocks.forEach((b, i) => {
    const place = order.indexOf(i);
    b.from.copy(b.group.parent!.worldToLocal(new THREE.Vector3(0, -1.3 + place * 0.06, 3.4)));
    b.delay = 0.35 + b.home.z * 2.2 + (place / blocks.length) * 0.55; // the back of a screen first
  });

  // --- time ------------------------------------------------------------------------

  const pointer = new THREE.Vector2(), eased = new THREE.Vector2();
  let time = still ? 99 : 0, last = 0, raf = 0, running = false, visible = true;

  function pose(dt: number) {
    for (const d of devices) {
      d.focus += (d.wanted - d.focus) * (still ? 1 : 1 - Math.exp(-dt * 6));
      d.group.position.copy(d.base);
      d.group.position.z += d.focus * 0.9;
      d.group.position.y += d.focus * 0.12;
      d.group.rotation.y = d.turn * (1 - d.focus * 0.45);
      const seen = clamp((time - 0.1) / 0.7);
      d.group.children.forEach((c) => c !== d.screen && c.scale.setScalar(0.86 + 0.14 * (1 - (1 - seen) ** 3)));
    }
    for (const b of blocks) {
      const t = clamp((time - b.delay) / 0.95), k = t === 1 ? 1 : outBack(t);
      const owner = devices.find((d) => d.screen === b.group.parent)!;
      b.group.position.lerpVectors(b.from, b.home, k);
      b.group.position.z += Math.sin(t * Math.PI) * 0.9 + b.home.z * owner.focus * 1.6; // focus: the layers open
      b.group.scale.setScalar(0.34 + 0.66 * t);
      b.group.rotation.set((1 - t) * (-1.25), 0, (1 - t) * b.spin * 0.35);
    }
    eased.lerp(pointer, still ? 0 : 1 - Math.exp(-dt * 4));
    world.rotation.y = eased.x * 0.16;
    world.rotation.x = 0.07 + eased.y * 0.07;
    for (const r of rings) r.m.uniforms.head.value = r.phase + time * 0.55 + (still ? 1 : 0);
  }
  function draw(now: number) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (!still) time += dt;
    pose(dt);
    renderer.render(scene, camera);
    if (running) raf = requestAnimationFrame(draw);
  }
  function update() {
    const wanted = visible && !document.hidden && !still;
    if (wanted && !running) { running = true; last = performance.now(); raf = requestAnimationFrame(draw); }
    if (!wanted && running) { running = false; cancelAnimationFrame(raf); }
  }
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // the three devices always fit, whatever the shape of the window
    const half = Math.tan(THREE.MathUtils.degToRad(13));
    camera.position.set(0, 0.5, Math.max(2.62 / half, 5.55 / (half * camera.aspect)) + 2.4);
    camera.lookAt(0, -0.32, 0);
    camera.updateProjectionMatrix();
    if (!running) draw(performance.now());
  }
  const move = (e: PointerEvent) => {
    if (e.pointerType === "mouse") pointer.set((e.clientX / innerWidth) * 2 - 1, (e.clientY / innerHeight) * 2 - 1);
  };
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; update(); });
  const ro = new ResizeObserver(resize);
  io.observe(canvas);
  ro.observe(canvas);
  addEventListener("pointermove", move, { passive: true });
  document.addEventListener("visibilitychange", update);
  resize();
  onReady();
  update();

  return {
    /** Bring the device of a platform forward, its layers open; `null`: none. */
    show(p: Platform | null) {
      computer.wanted = Number(p === "macos" || p === "windows" || p === "linux");
      android.wanted = Number(p === "android");
      iphone.wanted = Number(p === "ios");
      if (computer.wanted) for (const [name, g] of Object.entries(chrome)) g!.visible = name === p;
      if (!running) draw(performance.now());
    },
    stop() {
      running = false;
      cancelAnimationFrame(raf);
      io.disconnect();
      ro.disconnect();
      removeEventListener("pointermove", move);
      document.removeEventListener("visibilitychange", update);
      scene.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        for (const x of [m.material ?? []].flat() as THREE.MeshBasicMaterial[]) { x.map?.dispose(); x.dispose(); }
      });
      scene.environment?.dispose();
      renderer.dispose();
    },
  };
}
