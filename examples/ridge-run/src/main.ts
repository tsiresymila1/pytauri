// Entry point: open the view, load the first road, run.
import { exposeForTests } from "./e2e";
import { Game } from "./game/game";
import { loadAssets } from "./scene/assets";
import { View } from "./scene/view";
import { byId } from "./ui/dom";
import "./style.css";

const assets = await loadAssets();
const view = new View(byId<HTMLCanvasElement>("view"), assets);
await view.renderer.init();
const game = new Game(view, assets);
if (await game.load(7)) {
  view.renderer.setAnimationLoop((now) => game.tick(now));
  exposeForTests(game, view);
}
