// Entry point: load the files, open the view, show the first road, run.
import { exposeForTests } from "./e2e";
import { Game } from "./game/game";
import { loadAssets } from "./scene/assets";
import { View } from "./scene/view";
import { byId } from "./ui/dom";
import "./style.css";

const FIRST_ROAD = 7;

async function start() {
  const assets = await loadAssets();
  const view = new View(byId<HTMLCanvasElement>("view"), assets);
  await view.renderer.init();
  const game = new Game(view, assets);
  if (!(await game.load(FIRST_ROAD))) return; // the menu says why
  view.renderer.setAnimationLoop((now) => game.tick(now));
  exposeForTests(game, view);
}

start().catch((e) => {
  console.error(e);
  const reason = e instanceof Error ? e.message : (e?.target?.src ?? e);
  byId("record").textContent = `The game could not start: ${reason}`;
});
