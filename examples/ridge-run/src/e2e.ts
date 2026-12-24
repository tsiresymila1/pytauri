// For e2e/drive.py: laps by the autopilot, faster than real time, and pictures of them.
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

  /** Drive on for `seconds`, then a JPEG (data URL) and the cost of its frame. */
  function shot(seconds: number) {
    view.resize(SIZE.width, SIZE.height, 1);
    for (let i = 0; i < seconds * 60; i++) {
      game.race.step(true);
      game.race.step(true);
      if (i > (seconds - 1) * 60) game.draw(1, FRAME); // the camera settles
    }
    refreshShadows(view);
    renderer.info.reset();
    const start = performance.now();
    game.draw(1, FRAME);
    const cpu_ms = performance.now() - start;
    const copy = Object.assign(document.createElement("canvas"), SIZE);
    copy.getContext("2d")!.drawImage(renderer.domElement, 0, 0);
    const { drawCalls, triangles } = renderer.info.render;
    return { jpeg: copy.toDataURL("image/jpeg", 0.9), cpu_ms, drawCalls, triangles };
  }

  Object.assign(window, { ridgeRun: { backend: view.backend, lap, shot } });
}

/** three.js draws the shadows once per tick of its own loop, which `lap` stopped. */
function refreshShadows(view: View) {
  const { _nodes } = view.renderer as unknown as { _nodes: { nodeFrame: { update(): void } } };
  _nodes.nodeFrame.update();
}
