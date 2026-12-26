/**
 * The screen of a phone: the color of its bars, fullscreen, orientation.
 *
 * ```ts
 * import { setBars, setFullscreen, setOrientation } from "pytauri-next/screen";
 *
 * document.documentElement.dataset.theme = "dark";
 * await setBars(); // the bars take the background of the page
 * ```
 *
 * For now on Android; on a computer, `setFullscreen` changes the windows of the app, the
 * others do nothing. Needs `pytauri-next-wheel` 0.9.22.
 *
 * @module
 */

import { pyInvoke } from "tauri-plugin-pytauri-next-api";

/** `auto`: the page turns with the phone. */
export type Orientation = "auto" | "portrait" | "landscape";

/** `#rrggbb` for any color of CSS; `null` if it is transparent. */
function hex(color: string): string | null {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const context = canvas.getContext("2d")!;
  context.fillStyle = "transparent"; // kept if `color` is not one
  context.fillStyle = color;
  context.fillRect(0, 0, 1, 1);
  const [red, green, blue, alpha] = context.getImageData(0, 0, 1, 1).data;
  if (!alpha) return null;
  return `#${[red, green, blue].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

function pageColor(): string | null {
  for (const element of [document.body, document.documentElement]) {
    const color = hex(getComputedStyle(element).backgroundColor);
    if (color) return color;
  }
  return null;
}

/**
 * Paint the bars of the system; their icons become white or black.
 *
 * @param color - Any color of CSS. Without it, the background of the page as it is now: with
 * a CSS transition, give the color instead. `null`: as at the start of the app.
 */
export async function setBars(color?: string | null): Promise<void> {
  const value = color === undefined ? pageColor() : color && hex(color);
  if (color && !value) throw new Error(`not a color: ${color}`);
  await pyInvoke("screen:set_bars", value);
}

/**
 * Hide the bars of the system, and keep the screen on (games, videos). The page then leaves
 * room for the camera itself: `env(safe-area-inset-top)` in its CSS.
 */
export async function setFullscreen(on: boolean): Promise<void> {
  await pyInvoke("screen:set_fullscreen", on);
}

/** Choose how the phone is held. */
export async function setOrientation(orientation: Orientation): Promise<void> {
  await pyInvoke("screen:set_orientation", orientation);
}
