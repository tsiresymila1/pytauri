// Pictures of the view, of any size, whatever the window is.
import type { Viewer } from "./viewer";

export type Size = { width: number; height: number };

const BEST = 40;

/** Draw into `copy`, of the same size, then encode it. `pictures`: how many are averaged, see
 * `Picture`; `before`: see `Viewer.renderFinely`. */
export function capture(
  viewer: Viewer,
  copy: HTMLCanvasElement,
  type = "image/jpeg",
  pictures = 0,
  before?: (part: number) => void,
): Promise<ArrayBuffer> {
  viewer.renderFinely(pictures, before);
  copy.getContext("2d")!.drawImage(viewer.canvas, 0, 0); // same task: the frame is still there
  return encode(copy, type);
}

export async function encode(canvas: HTMLCanvasElement, type = "image/jpeg"): Promise<ArrayBuffer> {
  const picture = await new Promise<Blob | null>((ok) => canvas.toBlob(ok, type, 0.92));
  if (!picture) throw new Error("this picture is too large for the memory");
  return picture.arrayBuffer();
}

/** While `task` runs, the view has this size and only draws when it is asked. */
export async function inSize<T>(viewer: Viewer, { width, height }: Size, task: () => Promise<T>) {
  viewer.pause();
  viewer.overlay.visible = false;
  viewer.resize(width, height, 1);
  try {
    return await task();
  } finally {
    viewer.overlay.visible = true;
    viewer.fit();
    viewer.play();
  }
}

export async function photograph(viewer: Viewer, size: Size, type: string): Promise<ArrayBuffer> {
  const copy = Object.assign(document.createElement("canvas"), size);
  return inSize(viewer, size, () => capture(viewer, copy, type, BEST));
}
