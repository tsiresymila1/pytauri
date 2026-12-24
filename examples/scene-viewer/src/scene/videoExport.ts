// Video export: each frame is drawn here and sent to Python, which encodes them.
import type { CameraPath } from "./cameraPath";
import * as api from "../client/apiClient";
import type { Viewer } from "./viewer";

const SIZE = { width: 1280, height: 720 };

type Video = { path: string; fps: number; seconds: number };

/** Returns the path of the video. `onProgress` gets the frames done and the total. */
export async function exportVideo(
  viewer: Viewer,
  cameraPath: CameraPath,
  { path, fps, seconds }: Video,
  onProgress: (done: number, total: number) => void,
): Promise<string> {
  const total = Math.round(seconds * fps);
  const copy = Object.assign(document.createElement("canvas"), SIZE);
  viewer.pause();
  viewer.resize(SIZE.width, SIZE.height, 1);
  try {
    await api.exportBegin({ path, fps });
    for (let i = 0; i < total; i++) {
      cameraPath.seek(i / (total - 1));
      await api.exportFrame(await capture(viewer, copy)); // raw bytes: no JSON, no base64
      onProgress(i + 1, total);
    }
    return await api.exportFinish();
  } finally {
    viewer.fit();
    viewer.play();
  }
}

/** The view as a JPEG. */
async function capture(viewer: Viewer, copy: HTMLCanvasElement): Promise<ArrayBuffer> {
  viewer.render();
  copy.getContext("2d")!.drawImage(viewer.canvas, 0, 0); // same task: the frame is still there
  const jpeg = await new Promise<Blob>((ok) => copy.toBlob((b) => ok(b!), "image/jpeg", 0.92));
  return jpeg.arrayBuffer();
}
