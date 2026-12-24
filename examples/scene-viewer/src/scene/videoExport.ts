// Video export: each frame is drawn here and sent to Python, which encodes them.
import * as api from "../client/apiClient";
import type { CameraPath } from "./cameraPath";
import { capture, inSize, type Size } from "./capture";
import type { Viewer } from "./viewer";

type Video = { path: string; fps: number; seconds: number; size: Size };

/** Returns the path of the video. `onProgress` gets the frames done and the total. */
export async function exportVideo(
  viewer: Viewer,
  cameraPath: CameraPath,
  { path, fps, seconds, size }: Video,
  onProgress: (done: number, total: number) => void,
): Promise<string> {
  const total = Math.round(seconds * fps);
  const copy = Object.assign(document.createElement("canvas"), size);
  viewer.drive(null);
  return inSize(viewer, size, async () => {
    await api.exportBegin({ path, fps });
    for (let i = 0; i < total; i++) {
      cameraPath.seek(i / (total - 1));
      await api.exportFrame(await capture(viewer, copy)); // raw bytes: no JSON, no base64
      onProgress(i + 1, total);
    }
    return api.exportFinish();
  });
}
