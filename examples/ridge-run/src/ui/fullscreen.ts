// The window fills the screen, or not.
import { getCurrentWindow } from "pytauri-next/window";

export async function toggleFullscreen() {
  const window = getCurrentWindow();
  await window.setFullscreen(!(await window.isFullscreen()));
}

/** Leave it. Tells whether there was something to leave. */
export async function leaveFullscreen(): Promise<boolean> {
  const window = getCurrentWindow();
  if (!(await window.isFullscreen())) return false;
  await window.setFullscreen(false);
  return true;
}

/** The window as large as the screen allows, or back to its size. */
export const toggleMaximized = () => getCurrentWindow().toggleMaximize();
