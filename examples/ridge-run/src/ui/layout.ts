// What the window has room for, as classes on <html>: small.css does the rest.
import { byId } from "./dom";

/** Some Android devices say that they have a mouse: `pointer` is not enough. */
export const PHONE = /Android|iPhone|iPad/.test(navigator.userAgent);
const coarse = matchMedia("(pointer: coarse)");
const narrow = matchMedia("(max-width: 640px)"); // the same sizes as in small.css
const low = matchMedia("(max-height: 520px)");

function arrange() {
  const touch = PHONE || coarse.matches;
  const pads = touch || narrow.matches;
  const compact = pads || low.matches;
  const classes = document.documentElement.classList;
  classes.toggle("touch", touch); // fingers, no keyboard
  classes.toggle("pads", pads); // buttons on the screen, to drive
  classes.toggle("compact", compact); // the options fold, so that the car is seen
  byId<HTMLDetailsElement>("more").open = !compact;
}

export function watchLayout() {
  arrange();
  for (const query of [coarse, narrow, low]) query.onchange = arrange;
}
