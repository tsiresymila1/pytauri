// For e2e/drive.py: laps by the autopilot, faster than real time, and pictures of them.
import { Vector3 } from "three/webgpu";
import type { Game } from "./game/game";
import type { Best } from "./game/race";
import { VEHICLES } from "./game/settings";
import type { ViewName } from "./scene/cameras";
import { type Moment, setMoment } from "./scene/daylight";
import type { View } from "./scene/view";
import { autopilot } from "./sim/autopilot";
import { DT } from "./sim/car";
import { LANE } from "./sim/traffic";

const SIZE = { width: 1280, height: 720 };
const FRAME = 1 / 60;

type Shot = {
  seconds?: number;
  at?: number; // point of the road to start from
  from?: [number, number, number]; // look at the car from there, metres, in its own axes
  view?: ViewName;
  look?: number; // radians to the left
  moment?: Moment;
  size?: { width: number; height: number };
};

export function exposeForTests(game: Game, view: View) {
  const { renderer } = view;

  /** One full lap. The game loop is stopped from then on. */
  async function lap() {
    renderer.setAnimationLoop(null);
    Object.assign(game.preferences.values, { traffic: "none", difficulty: "hard" });
    await game.prepare();
    game.start();
    const { race } = game;
    const { car } = race;
    race.best = null;
    let hits = 0;
    let top = 0;
    for (let t = 0; t < 300 && !race.best; t += DT) {
      race.step(true);
      if (car.hit > 1) hits++;
      car.hit = 0;
      top = Math.max(top, car.forward);
    }
    await game.saved;
    const best = race.best as Best | null; // set by step()
    return { time_ms: best?.time_ms, ghost: best?.ghost.length, hits, top: Math.round(top * 3.6) };
  }

  /** Drive on, then a JPEG (data URL) and the cost of its frame. */
  function shot({ seconds = 1, at, from, view: name, look, moment, size = SIZE }: Shot) {
    view.resize(size.width, size.height, 1);
    if (moment) setMoment(moment, view.scene, view.sun);
    if (at !== undefined) game.race.car.reset(at);
    game.stage.look(name ?? "chase");
    game.stage.lookAround.hold(look ?? null);
    for (let i = 0; i < seconds * 60; i++) {
      game.race.step(true);
      game.race.step(true);
      if (i > (seconds - 1) * 60) game.draw(1, FRAME); // the camera settles
    }
    nextFrame(view);
    renderer.info.reset();
    const start = performance.now();
    game.draw(1, FRAME);
    const cpu_ms = performance.now() - start;
    if (from) lookAtCar(from);
    const copy = Object.assign(document.createElement("canvas"), size);
    copy.getContext("2d")!.drawImage(renderer.domElement, 0, 0);
    const { drawCalls, triangles } = renderer.info.render;
    return { jpeg: copy.toDataURL("image/jpeg", 0.9), cpu_ms, drawCalls, triangles };
  }

  /** Another number of vehicles, already on their way. */
  async function traffic(level: keyof typeof VEHICLES) {
    game.preferences.values.traffic = level; // not saved: only for this run
    await game.prepare();
    game.start();
    for (let t = 0; t < 4; t += DT) game.race.step(true);
  }

  function lookAtCar(from: [number, number, number]) {
    const { x, y, z, yaw } = game.race.pose(1);
    const up = new Vector3(0, 1, 0);
    view.camera.position
      .set(...from)
      .applyAxisAngle(up, yaw)
      .add({ x, y, z });
    view.camera.lookAt(x, y + 0.6, z);
    nextFrame(view);
    view.render();
  }

  /** Ram the vehicle ahead, then go through a red light: what happened? */
  function rules() {
    const { race } = game;
    const { car, lights } = race;
    const other = race.traffic.vehicles.find((v) => v.way > 0)!;
    car.reset(Math.floor(other.s / car.track.step) - 8);
    const full = { throttle: 1, brake: 0, steer: 0, handbrake: false };
    let shock = 0;
    let closest = Infinity;
    for (let t = 0; t < 8 && !shock; t += DT) {
      autopilot(car, race.input, { offset: -LANE, limit: Infinity }); // sees no one
      race.step(false);
      const distance = Math.hypot(other.x - car.x, other.z - car.z);
      if (car.hit > 0 && distance < 6) shock = car.hit; // not the rail
      car.hit = 0;
      closest = Math.min(closest, distance);
    }
    const [crossing] = lights.crossings;
    while (lights.color(0) !== "red") lights.step(1);
    car.reset(Math.floor((crossing - 20) / car.track.step));
    const before = race.lapTime;
    let seconds = 0;
    for (; seconds < 4; seconds += DT) {
      Object.assign(race.input, full);
      race.step(false);
    }
    return { shock, closest, penalty: race.lapTime - before - seconds };
  }

  /** Milliseconds per frame at this size, the work of the GPU included. */
  async function bench(width: number, height: number, frames = 90) {
    const { device } = renderer.backend as unknown as { device?: GPUDevice };
    view.resize(width, height, 1);
    let start = 0;
    for (let i = 0; i < frames + 10; i++) {
      if (i === 10) {
        await device?.queue.onSubmittedWorkDone();
        start = performance.now();
      }
      nextFrame(view);
      game.race.step(true);
      game.race.step(true);
      game.draw(1, FRAME);
    }
    await device?.queue.onSubmittedWorkDone();
    return (performance.now() - start) / frames;
  }

  Object.assign(window, {
    ridgeRun: { backend: view.backend, lap, shot, traffic, rules, bench },
  });
}

/** three.js draws the scene and its shadows once per tick of its own loop, which `lap` stopped. */
function nextFrame(view: View) {
  const { _nodes } = view.renderer as unknown as { _nodes: { nodeFrame: { update(): void } } };
  _nodes.nodeFrame.update();
}
