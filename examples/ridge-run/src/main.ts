// Entry point: load the files, open the view, show the first road, run.
import engineLoops from "./assets/engine.bin?url";
import { exposeForTests } from "./e2e";
import { Game } from "./game/game";
import { loadAssets } from "./scene/assets";
import { View } from "./scene/view";
import { byId } from "./ui/dom";
import { watchLayout } from "./ui/layout";
import { loading } from "./ui/loading";

const FIRST_ROAD = 7;
const FILES = 0.55; // of the loading screen; the rest is for the road and the shaders

async function start() {
  const engine = fetch(engineLoops).then((file) => file.arrayBuffer());
  const assets = await loadAssets((share) => loading.show("Loading the pictures", share * FILES));
  const view = new View(byId<HTMLCanvasElement>("view"), assets);
  await view.renderer.init();
  const game = new Game(view, assets, await engine);
  if (!(await game.load(FIRST_ROAD))) return; // the loading screen says why
  view.renderer.setAnimationLoop((now) => game.tick(now));
  exposeForTests(game, view);
}

watchLayout();
start().catch((e) => {
  console.error(e);
  const reason = e instanceof Error ? e.message : (e?.target?.src ?? e);
  loading.fail(`The game could not start: ${reason}`);
});
