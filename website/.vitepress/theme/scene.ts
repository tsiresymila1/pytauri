// The hero: Helio (Helio.vue), one app on a computer, an Android phone and an iPhone.
// The devices are 3D (WebGL); their screens are the live page, laid on the glass by a CSS transform.
// Loaded after the page (three.js is a separate chunk), paused when nobody looks.
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export type Platform = "macos" | "windows" | "linux" | "android" | "ios";

const YELLOW = "#ffd43b";
const clamp = (t: number) => Math.min(1, Math.max(0, t));
const outExpo = (t: number) => (t >= 1 ? 1 : 1 - 2 ** (-9 * t));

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

export interface Screens { computer: HTMLElement; android: HTMLElement; iphone: HTMLElement }

export function mount(canvas: HTMLCanvasElement, screens: Screens, onReady: () => void) {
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

  interface Device { group: THREE.Group; focus: number; wanted: number; base: THREE.Vector3; turn: number }
  function device(x: number, y: number, z: number, turn: number): Device {
    const group = new THREE.Group();
    world.add(group);
    return { group, focus: 0, wanted: 0, base: new THREE.Vector3(x, y, z), turn };
  }
  /** Lay a page on the glass; `width` in the units of the scene. */
  const pages: { element: HTMLElement; glass: THREE.Object3D }[] = [];
  function lay(element: HTMLElement, d: Device, width: number) {
    const glass = new THREE.Object3D(), k = width / element.offsetWidth;
    glass.scale.set(k, -k, 1); // from the pixels of the page, whose y goes down
    glass.position.set(-width / 2, (element.offsetHeight * k) / 2, 0.012);
    d.group.add(glass);
    pages.push({ element, glass });
  }
  /**
   * One flat matrix per page, from its pixels to those of the canvas, perspective included.
   * Not `CSS3DRenderer`: its nested 3D layers, at this small scale, stay black in a WebKit capture.
   */
  const m = new THREE.Matrix4();
  function project(w: number, h: number) {
    for (const { element, glass } of pages) {
      const e = m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(glass.matrixWorld).elements;
      const out: number[] = [];
      for (let c = 0; c < 4; c++) {
        const x = e[c * 4], y = e[c * 4 + 1], persp = e[c * 4 + 3];
        out.push(((persp + x) * w) / 2, ((persp - y) * h) / 2, c === 2 ? e[15] : 0, persp);
      }
      element.style.transform = `matrix3d(${out.map((v) => (v / e[15]).toFixed(9)).join()})`;
    }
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

  lay(screens.computer, computer, 6.36);

  // --- the phones, in front of the keyboard: nothing of the scene is drawn over their pages ---

  function phone(d: Device, r: number) {
    const w = 1.86, h = 3.86;
    const body = new THREE.Mesh(slab(w + 0.12, h + 0.12, 0.16, r + 0.04, 0.03), metal);
    body.position.z = -0.21;
    const front = new THREE.Mesh(slab(w + 0.04, h + 0.04, 0.01, r, 0.004), glass);
    front.position.z = -0.01;
    d.group.add(body, front);
  }
  const android = device(-4.05, -0.5, 2.75, 0.3), iphone = device(4.05, -0.5, 2.75, -0.3);
  phone(android, 0.24);
  lay(screens.android, android, 1.84);
  phone(iphone, 0.32);
  lay(screens.iphone, iphone, 1.84);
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

  // --- time ------------------------------------------------------------------------

  const pointer = new THREE.Vector2(), eased = new THREE.Vector2();
  let time = still ? 99 : 0, last = 0, raf = 0, running = false, visible = true;

  function pose(dt: number) {
    devices.forEach((d, i) => {
      d.focus += (d.wanted - d.focus) * (still ? 1 : 1 - Math.exp(-dt * 6));
      const in_ = outExpo(clamp((time - i * 0.12) / 1.3)); // they come from below, one after the other
      d.group.position.copy(d.base);
      d.group.position.y += d.focus * 0.2 - (1 - in_) * 1.6;
      d.group.position.z += d.focus * (d === computer ? 0.7 : 0.35) - (1 - in_) * 2;
      d.group.rotation.set((1 - in_) * -0.5, d.turn * (1 - d.focus * 0.6), 0);
    });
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
    project(canvas.clientWidth, canvas.clientHeight);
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
