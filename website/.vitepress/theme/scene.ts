// The hero: one pile of blocks becomes the same app on a computer, an Android phone and an
// iPhone. The screens are those of `pytauri-next new`: a sidebar on a computer, tabs on a phone.
// Loaded after the page (three.js is a separate chunk), paused when nobody looks.
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export type Platform = "macos" | "windows" | "linux" | "android" | "ios";
type Draw = (c: CanvasRenderingContext2D, w: number, h: number) => void;

const BLUE = "#2f7fd6", YELLOW = "#ffd43b";
const LIGHT = { page: "#eef1f6", panel: "#d5dce6", text: "#161a22", quiet: "#687385", field: "#ffffff" };
const DARK = { page: "#0c0e13", panel: "#20242e", text: "#f4f6fa", quiet: "#98a2b3", field: "#171a22" };
const PX = 150; // texture pixels per unit

// the icons of the template, in a 24 x 24 box
const ICONS = [
  "M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z",
  "M4 6l1.5 1.5L8 5M4 13l1.5 1.5L8 12M4 20l1.5 1.5L8 19M12 6h8M12 13h8M12 20h8",
  "M4 7h8M18 7h2M4 17h2M12 17h8M15 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6M9 14a3 3 0 1 0 0 6 3 3 0 0 0 0-6",
];
const PAGES = ["Home", "Tasks", "Settings"];
const TASKS: [string, boolean][] = [["Write it in Python", true], ["Run it on my phone", true], ["Send it to a friend", false]];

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
  const metal = new THREE.MeshStandardMaterial({ color: "#8d96a5", metalness: 0.95, roughness: 0.32 });
  const glass = new THREE.MeshStandardMaterial({ color: "#05070b", metalness: 0.2, roughness: 0.25 });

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
    const body = new THREE.Mesh(slab(w, h, 0.05, r), new THREE.MeshStandardMaterial({ color, roughness: 0.55, metalness: 0, emissive: color, emissiveIntensity: 0.3 }));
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
  const task = (i: number, p: typeof LIGHT, size: number): Draw => (c, w, h) => {
    const [label, done] = TASKS[i], s = size * 1.05, x = size * 0.8, y = (h - s) / 2;
    c.beginPath();
    c.roundRect(x, y, s, s, s * 0.25);
    c.fillStyle = done ? BLUE : p.page;
    c.fill();
    c.lineWidth = 0.012;
    c.strokeStyle = done ? BLUE : p.quiet;
    c.stroke();
    if (done) {
      c.beginPath();
      c.moveTo(x + s * 0.25, y + s * 0.52);
      c.lineTo(x + s * 0.44, y + s * 0.7);
      c.lineTo(x + s * 0.76, y + s * 0.32);
      c.strokeStyle = "#fff";
      c.lineWidth = s * 0.13;
      c.lineCap = c.lineJoin = "round";
      c.stroke();
    }
    text(label, size, done ? p.quiet : p.text, x + s + size * 0.7, "left", 500)(c, w, h);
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

  block(computer, 0, 0, 5.9, 3.55, 0.05, LIGHT.page, 0.12);
  block(computer, 0, 1.6, 5.9, 0.35, 0.13, LIGHT.panel, 0.1, text("my-app", 0.15, LIGHT.quiet, 0, "center"));
  block(computer, -2.2, -0.19, 1.45, 3.1, 0.13, LIGHT.panel, 0.08);
  PAGES.forEach((name, i) =>
    block(computer, -2.2, 1.06 - i * 0.42, 1.25, 0.36, 0.23, i === 1 ? BLUE : LIGHT.panel, 0.08, (c, w, h) => {
      const color = i === 1 ? "#ffffff" : LIGHT.text;
      icon(c, i, 0.1, h / 2 - 0.09, 0.18, color);
      text(name, 0.16, color, 0.37, "left", 500)(c, w, h);
    }));
  block(computer, 0.62, 1.05, 3.8, 0.45, 0.1, LIGHT.page, 0.05, text("Tasks", 0.31, LIGHT.text, 0.02));
  block(computer, 0.27, 0.52, 3.1, 0.4, 0.15, LIGHT.field, 0.08, text("New task", 0.16, LIGHT.quiet, 0.15, "left", 400));
  block(computer, 2.2, 0.52, 0.64, 0.4, 0.2, BLUE, 0.08, text("Add", 0.17, "#ffffff", 0, "center"));
  TASKS.forEach((_, i) => block(computer, 0.62, -0.08 - i * 0.5, 3.8, 0.44, 0.15, LIGHT.panel, 0.08, task(i, LIGHT, 0.17)));

  // the buttons of the window: the only thing that differs from one computer to another
  const chrome: Partial<Record<Platform, THREE.Group>> = {};
  const buttons = (p: Platform, draw: Draw) => {
    const g = new THREE.Group(), f = face(5.9, 0.35, draw);
    f.position.set(0, 0, 0.072);
    g.add(f);
    blocks[1].group.add(g);
    g.visible = p === "macos";
    chrome[p] = g;
  };
  buttons("macos", (c, _w, h) => ["#ff5f57", "#febc2e", "#28c840"].forEach((color, i) => {
    c.fillStyle = color;
    c.beginPath();
    c.arc(0.2 + i * 0.19, h / 2, 0.06, 0, 7);
    c.fill();
  }));
  buttons("windows", (c, w, h) => {
    c.strokeStyle = LIGHT.text;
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
    c.fillStyle = "#cbd2dc";
    c.beginPath();
    c.arc(x, y, 0.09, 0, 7);
    c.fill();
    c.strokeStyle = LIGHT.text;
    c.lineWidth = 0.016;
    c.beginPath();
    c.moveTo(x - s, y - s); c.lineTo(x + s, y + s);
    c.moveTo(x + s, y - s); c.lineTo(x - s, y + s);
    c.stroke();
  });

  // --- the phones -------------------------------------------------------------

  function phone(d: Device, p: typeof LIGHT, android: boolean) {
    const w = 1.86, h = 3.86, r = android ? 0.24 : 0.32;
    const body = new THREE.Mesh(slab(w + 0.12, h + 0.12, 0.16, r + 0.04, 0.03), metal);
    body.position.z = -0.21;
    const front = new THREE.Mesh(slab(w + 0.04, h + 0.04, 0.01, r, 0.004), glass);
    front.position.z = -0.01;
    d.group.add(body, front);
    block(d, 0, 0, w - 0.05, h - 0.05, 0.02, p.page, r - 0.04, (c, W) => {
      c.fillStyle = "#05070b";
      c.beginPath();
      if (android) c.arc(W / 2, 0.17, 0.055, 0, 7);
      else c.roundRect(W / 2 - 0.26, 0.1, 0.52, 0.15, 0.075);
      c.fill();
      c.fillStyle = p.text;
      c.font = `600 0.115px "Geist Variable", sans-serif`;
      c.fillText("9:41", 0.2, 0.215);
    });
    block(d, 0, 1.3, 1.56, 0.36, 0.08, p.page, 0.04, text("Tasks", 0.27, p.text, 0.02));
    block(d, 0, 0.88, 1.56, 0.34, 0.13, p.field, 0.09, text("New task", 0.14, p.quiet, 0.12, "left", 400));
    block(d, 0, 0.47, 1.56, 0.34, 0.18, BLUE, 0.09, text("Add", 0.15, "#ffffff", 0, "center"));
    TASKS.forEach((_, i) => block(d, 0, 0 - i * 0.43, 1.56, 0.38, 0.13, p.panel, 0.08, task(i, p, 0.135)));
    block(d, 0, -1.55, 1.7, 0.56, 0.13, p.panel, 0.18);
    PAGES.forEach((name, i) =>
      block(d, (i - 1) * 0.55, -1.55, 0.5, 0.46, 0.22, p.panel, 0.1, (c, W) => {
        const color = i === 1 ? (p === DARK ? "#6cb0ff" : BLUE) : p.quiet;
        if (android && i === 1) { // the pill of Android
          c.fillStyle = "rgba(47,127,214,.24)";
          c.beginPath();
          c.roundRect(0.05, 0.03, W - 0.1, 0.22, 0.11);
          c.fill();
        }
        icon(c, i, W / 2 - 0.085, 0.055, 0.17, color);
        c.fillStyle = color;
        c.textAlign = "center";
        c.font = `500 0.09px "Geist Variable", sans-serif`;
        c.fillText(name, W / 2, 0.375);
      }));
  }
  const android = device(-4.4, -0.45, 1.3, 0.34), iphone = device(4.4, -0.45, 1.3, -0.34);
  phone(android, LIGHT, true);
  phone(iphone, DARK, false);
  const devices = [computer, android, iphone];

  // --- the two rings of the logo ------------------------------------------------

  const rings = [["#5a9fd4", -0.1, 0], [YELLOW, 0.1, Math.PI]].map(([color, tilt, phase]) => {
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { color: { value: new THREE.Color(color as string) }, head: { value: phase as number } },
      vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
      fragmentShader: `uniform vec3 color; uniform float head; varying vec2 vUv;
        void main(){ float tail = fract(head / 6.2831853 - vUv.x); float f = pow(1. - tail, 3.);
        gl_FragColor = vec4(color * (.35 + 1.6 * f), .16 + .84 * f); }`,
    });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(6.6, 0.026, 8, 220), m);
    ring.rotation.set(Math.PI / 2 + 0.16, tilt as number, 0);
    ring.position.set(0, -0.35, -0.6); // in front, it passes under the screens
    world.add(ring);
    return { m, phase: phase as number };
  });

  // --- before: one pile, in the middle -------------------------------------------

  world.updateMatrixWorld(true);
  const order = [...blocks.keys()].sort((a, b) => ((a * 13) % 17) - ((b * 13) % 17));
  blocks.forEach((b, i) => {
    const place = order.indexOf(i);
    b.from.copy(b.group.parent!.worldToLocal(new THREE.Vector3(0, -1.3 + place * 0.085, 3.4)));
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
