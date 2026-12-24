// For e2e/drive.py: laps by the autopilot, faster than real time, and pictures of them.
import { Vector3 } from "three/webgpu";
import type { Game } from "./game/game";
import type { Best } from "./game/race";
import type { View } from "./scene/view";
import { DT } from "./sim/car";

const SIZE = { width: 1280, height: 720 };
const FRAME = 1 / 60;

export function exposeForTests(game: Game, view: View) {
  const { renderer } = view;

  /** One full lap. The game loop is stopped from then on. */
  async function lap() {
    renderer.setAnimationLoop(null);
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

  /**
   * Drive on for `seconds`, then a JPEG (data URL) and the cost of its frame.
   * `from`: look at the car from there (metres, in its own axes) instead of behind.
   */
  function shot(seconds: number, from?: [number, number, number]) {
    view.resize(SIZE.width, SIZE.height, 1);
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
    const copy = Object.assign(document.createElement("canvas"), SIZE);
    copy.getContext("2d")!.drawImage(renderer.domElement, 0, 0);
    const { drawCalls, triangles } = renderer.info.render;
    return { jpeg: copy.toDataURL("image/jpeg", 0.9), cpu_ms, drawCalls, triangles };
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

  Object.assign(window, { ridgeRun: { backend: view.backend, lap, shot, bench } });
}

/** three.js draws the scene and its shadows once per tick of its own loop, which `lap` stopped. */
function nextFrame(view: View) {
  const { _nodes } = view.renderer as unknown as { _nodes: { nodeFrame: { update(): void } } };
  _nodes.nodeFrame.update();
}
