// The game loop: fixed-step physics, interpolated rendering, resolution that follows the GPU.
import * as THREE from "three/webgpu";
import * as api from "./client/apiClient";
import { autopilot, Car, DT, type Input } from "./physics";
import { Sound } from "./sound";
import { parseTrack } from "./track";
import { buildCar, buildWorld, light, SUN } from "./world";
import "./style.css";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const canvas = $<HTMLCanvasElement>("view");
const GHOST_HZ = 10; // same as services/records.py

const renderer = new THREE.WebGPURenderer({ canvas, antialias: true, powerPreference: "high-performance" });
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.95;
await renderer.init();
const backend = (renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend ? "WebGPU" : "WebGL 2";

const scene = new THREE.Scene();
const sun = light(scene);
const camera = new THREE.PerspectiveCamera(60, 1, 0.3, 1600);
const player = buildCar();
const rival = buildCar(true);
rival.group.visible = false;
scene.add(player.group, rival.group);
const sound = new Sound();

// --- state -----------------------------------------------------------------------

let car!: Car;
let world: THREE.Group | null = null;
let seed = 7;
let driving = false; // false: the autopilot drives behind the menu
let countdown = 0;
let lapTime = 0;
let best: { time_ms: number; ghost: number[] } | null = null;
let recording: number[] = [];
let lastSaved: Promise<void> = Promise.resolve();
const input: Input = { throttle: 0, brake: 0, steer: 0, handbrake: false };
const last = { x: 0, y: 0, z: 0, yaw: 0 }; // the previous physics step, to interpolate

const clock = (ms: number) =>
  `${Math.floor(ms / 60000)}:${((Math.floor(ms / 10) / 100) % 60).toFixed(2).padStart(5, "0")}`;

function say(text: string, ms = 1600) {
  $("message").textContent = text;
  if (text && ms) setTimeout(() => $("message").textContent === text && say(""), ms);
}

function showBest() {
  const text = best ? `Best ${clock(best.time_ms)}` : "No lap yet";
  $("best").textContent = text;
  $("record").textContent = `${((car.track.n * car.track.step) / 1000).toFixed(1)} km. ${text}.`;
}

async function loadRoad(next: number) {
  $<HTMLButtonElement>("drive").disabled = true;
  const [buffer, record] = await Promise.all([api.trackLoad({ seed: next }), api.recordGet({ seed: next })]);
  seed = next;
  best = record;
  const old = world;
  car = new Car(parseTrack(buffer as ArrayBuffer));
  world = buildWorld(car.track);
  scene.add(world);
  if (old) {
    scene.remove(old);
    old.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      (m.material as THREE.Material | undefined)?.dispose();
      if (m instanceof THREE.InstancedMesh) m.dispose();
    });
  }
  // Shaders ready before the first metres. Bounded: three.js waits for animation frames,
  // which never come while the window is hidden.
  await Promise.race([renderer.compileAsync(scene, camera), new Promise((ok) => setTimeout(ok, 3000))]);
  showBest();
  toMenu();
  $<HTMLButtonElement>("drive").disabled = false;
}

function toMenu() {
  driving = false;
  $("menu").hidden = false;
  $("hud").hidden = true;
  say("");
}

function startRun() {
  car.reset(-4);
  driving = true;
  countdown = 3;
  lapTime = 0;
  recording = [];
  Object.assign(last, { x: car.x, y: car.y, z: car.z, yaw: car.yaw });
  snapCamera = true;
  $("menu").hidden = true;
  $("hud").hidden = false;
  (document.activeElement as HTMLElement | null)?.blur();
}

function finishLap() {
  const time_ms = Math.round(lapTime * 1000);
  const ghost = recording;
  const record = !best || time_ms < best.time_ms;
  say(record ? `New best ${clock(time_ms)}` : clock(time_ms), 3000);
  if (record) best = { time_ms, ghost };
  showBest();
  recording = [];
  lapTime = 0;
  if (record)
    lastSaved = api.recordSave({ seed, time_ms, ghost }).then(
      () => {},
      (e) => say(`Lap not saved: ${e}`, 5000),
    );
}

// --- input -------------------------------------------------------------------------

const down = new Set<string>();
const GAME_KEYS = new Set(["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"]);
addEventListener("keydown", (e) => {
  if (!driving) return;
  if (GAME_KEYS.has(e.code)) e.preventDefault();
  if (e.repeat) return;
  sound.start();
  down.add(e.code);
  if (e.code === "KeyR") startRun();
  if (e.code === "KeyM") sound.toggle();
  if (e.code === "Escape") toMenu();
});
addEventListener("keyup", (e) => down.delete(e.code));
addEventListener("blur", () => down.clear());

function readInput() {
  const on = (...codes: string[]) => (codes.some((c) => down.has(c)) ? 1 : 0);
  input.throttle = on("KeyW", "ArrowUp");
  input.brake = on("KeyS", "ArrowDown");
  input.steer = on("KeyA", "ArrowLeft") - on("KeyD", "ArrowRight");
  input.handbrake = !!on("Space");
  const pad = navigator.getGamepads?.().find((p) => p?.connected);
  if (!pad) return;
  const axis = pad.axes[0] ?? 0;
  if (Math.abs(axis) > 0.12) input.steer = -axis;
  input.throttle = Math.max(input.throttle, pad.buttons[7]?.value ?? 0);
  input.brake = Math.max(input.brake, pad.buttons[6]?.value ?? 0);
  input.handbrake ||= !!pad.buttons[0]?.pressed;
}

// --- simulation ----------------------------------------------------------------------

function step(bot: boolean) {
  Object.assign(last, { x: car.x, y: car.y, z: car.z, yaw: car.yaw });
  if (driving && countdown > 0) {
    const before = Math.ceil(countdown);
    countdown -= DT;
    if (countdown <= 0) say("Go");
    else if (Math.ceil(countdown) !== before || !$("message").textContent) say(String(Math.ceil(countdown)), 0);
    return;
  }
  if (bot) autopilot(car, input);
  car.step(input);
  if (!driving) return;
  // the clock runs from the line, not from the grid a few metres before it
  const length = car.track.n * car.track.step;
  if (car.progress < 0) return;
  if (recording.length / 4 <= lapTime * GHOST_HZ) recording.push(car.x, car.y, car.z, car.yaw);
  lapTime += DT;
  if (car.progress >= length) {
    car.progress -= length;
    finishLap();
  }
}

// --- rendering -----------------------------------------------------------------------

let snapCamera = true;
let wheelAngle = 0;
let shake = 0;
const eye = new THREE.Vector3();
const look = new THREE.Vector3();

function draw(alpha: number, dt: number) {
  const x = last.x + (car.x - last.x) * alpha;
  const y = last.y + (car.y - last.y) * alpha;
  const z = last.z + (car.z - last.z) * alpha;
  const yaw = last.yaw + (car.yaw - last.yaw) * alpha;
  player.group.position.set(x, y, z);
  player.group.rotation.set(car.pitch, yaw, 0, "YXZ");
  player.body.rotation.z = THREE.MathUtils.clamp(-car.yawRate * car.forward * 0.004, -0.07, 0.07);
  wheelAngle += (car.forward * dt) / 0.33;
  player.wheels.forEach((w, i) => {
    if (i < 2) w.rotation.y = car.steer * 0.45;
    w.children[0].rotation.x = wheelAngle;
  });
  player.brake.emissive.setHex(input.brake > 0 ? 0xff2a18 : 0x000000);

  // chase camera: behind the direction of travel, so that a slide shows
  const slide = Math.atan2(car.lateral, Math.max(8, Math.abs(car.forward)));
  const behind = yaw + slide * 0.6;
  const speed = Math.abs(car.forward);
  if (car.hit > 1) shake = Math.min(0.5, car.hit * 0.04);
  car.hit = 0;
  shake *= Math.exp(-6 * dt);
  look.set(x + Math.sin(yaw) * 5, y + 1.3, z + Math.cos(yaw) * 5);
  const wanted = new THREE.Vector3(x - Math.sin(behind) * 6.4, y + 2.3, z - Math.cos(behind) * 6.4);
  if (snapCamera) eye.copy(wanted);
  // follow the car exactly, ease only the swing around it
  else {
    eye.x += car.vx * dt;
    eye.z += car.vz * dt;
    eye.lerp(wanted, 1 - Math.exp(-7 * dt));
  }
  snapCamera = false;
  camera.position.copy(eye);
  camera.position.y += (Math.random() - 0.5) * shake;
  camera.lookAt(look);
  camera.fov = 58 + Math.min(16, speed * 0.26);
  camera.updateProjectionMatrix();

  sun.target.position.set(x + Math.sin(yaw) * 25, y, z + Math.cos(yaw) * 25);
  sun.position.copy(sun.target.position).addScaledVector(SUN, 160);

  drawGhost();
  if (driving) {
    $("kmh").textContent = String(Math.round(speed * 3.6));
    $("time").textContent = clock(lapTime * 1000);
  }
  // five gears: the pitch climbs, then drops at each change
  const gear = Math.min(4, Math.floor(speed / 13));
  sound.update(Math.min(1, (speed - gear * 13) / 16 + gear * 0.06), input.throttle, Math.abs(car.lateral), driving);
  renderer.render(scene, camera);
}

function drawGhost() {
  const g = best?.ghost;
  const at = lapTime * GHOST_HZ;
  const i = Math.floor(at) * 4;
  rival.group.visible = !!g && driving && lapTime > 0 && i + 8 <= g.length;
  if (!g || !rival.group.visible) return;
  const t = at % 1;
  const mix = (k: number) => g[i + k] + (g[i + 4 + k] - g[i + k]) * t; // yaw is not wrapped
  rival.group.position.set(mix(0), mix(1), mix(2));
  rival.group.rotation.y = mix(3);
}

// Resolution follows the GPU: lower it when frames are late, raise it back with margin.
let scale = 1;
let slow = 0;
function resize() {
  const ratio = Math.min(devicePixelRatio, 2) * scale;
  renderer.setPixelRatio(ratio);
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
}
addEventListener("resize", resize);
resize();

let frames = 0;
let since = performance.now();
function measure(now: number) {
  frames++;
  if (now - since < 1000) return;
  const fps = (frames * 1000) / (now - since);
  frames = 0;
  since = now;
  $("perf").textContent = `${Math.round(fps)} fps, ${backend}, ${Math.round(scale * 100)}%`;
  if (document.hidden) return;
  // two bad seconds in a row: a single hitch is not a slow GPU
  slow = fps < 52 ? slow + 1 : fps > 57 ? Math.min(0, slow) - 1 : 0;
  if (slow >= 2 && scale > 0.5) {
    scale = Math.max(0.5, scale - 0.15);
    slow = 0;
    resize();
  } else if (slow <= -10 && scale < 1) {
    scale = Math.min(1, scale + 0.1);
    slow = 0;
    resize();
  }
}

let previous = performance.now();
let debt = 0;
function tick(now: number) {
  const dt = Math.min(0.1, Math.max(0, (now - previous) / 1000));
  previous = now;
  if (driving) readInput();
  debt += dt;
  while (debt >= DT) {
    step(!driving);
    debt -= DT;
  }
  draw(debt / DT, dt);
  measure(now);
}

// --- menu ------------------------------------------------------------------------------

const load = (next: number) =>
  loadRoad(next).catch((e) => ($("record").textContent = `The road could not be loaded: ${e}`));
$("form").onsubmit = async (e) => {
  e.preventDefault();
  const wanted = $<HTMLInputElement>("seed").valueAsNumber;
  if (wanted !== seed) await loadRoad(wanted);
  sound.start();
  startRun();
};
$("random").onclick = () => {
  const next = Math.floor(Math.random() * 1_000_000);
  $<HTMLInputElement>("seed").value = String(next);
  void load(next);
};

await load(seed);
snapCamera = true;
renderer.setAnimationLoop(tick);

// for e2e/drive.py: laps by the autopilot, faster than real time, and pictures of them
Object.assign(window, {
  ridgeRun: {
    backend,
    async lap() {
      renderer.setAnimationLoop(null);
      startRun();
      let hits = 0;
      let top = 0;
      const had = best?.time_ms ?? Infinity;
      for (let i = 0; i < 300 / DT && (best?.time_ms ?? Infinity) >= had; i++) {
        step(true);
        if (car.hit > 1) hits++;
        car.hit = 0;
        top = Math.max(top, car.forward);
      }
      await lastSaved;
      return { time_ms: best?.time_ms, ghost: best?.ghost.length, hits, top: Math.round(top * 3.6) };
    },
    /** Drive on for `seconds`, then a JPEG (data URL) and the cost of a frame. */
    shot(seconds: number) {
      const copy = Object.assign(document.createElement("canvas"), { width: 1280, height: 720 });
      renderer.setPixelRatio(1);
      renderer.setSize(1280, 720, false);
      camera.aspect = 1280 / 720;
      for (let i = 0; i < seconds * 60; i++) {
        step(true);
        step(true);
        if (i > seconds * 60 - 60) draw(1, 1 / 60);
      }
      // three.js refreshes the shadows once per tick of its own loop, stopped here
      (renderer as unknown as { _nodes: { nodeFrame: { update(): void } } })._nodes.nodeFrame.update();
      renderer.info.reset();
      const start = performance.now();
      draw(1, 1 / 60);
      const cpu_ms = performance.now() - start;
      copy.getContext("2d")!.drawImage(canvas, 0, 0);
      const { drawCalls, triangles } = renderer.info.render;
      return { jpeg: copy.toDataURL("image/jpeg", 0.9), cpu_ms, drawCalls, triangles };
    },
  },
});
