// The window fills the screen, or not. A phone has no windows: there, nothing to do.
import { getCurrentWindow } from "pytauri-next/window";
import { PHONE } from "./layout";

export async function toggleFullscreen() {
  if (PHONE) return;
  const window = getCurrentWindow();
  await window.setFullscreen(!(await window.isFullscreen()));
}

/** Leave it. Tells whether there was something to leave. */
export async function leaveFullscreen(): Promise<boolean> {
  if (PHONE) return false;
  const window = getCurrentWindow();
  if (!(await window.isFullscreen())) return false;
  await window.setFullscreen(false);
  return true;
}

/** The window as large as the screen allows, or back to its size. */
export async function toggleMaximized() {
  if (!PHONE) await getCurrentWindow().toggleMaximize();
}
