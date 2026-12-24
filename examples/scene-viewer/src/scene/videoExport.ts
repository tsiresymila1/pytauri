// Video export: each frame is drawn here and sent to Python, which encodes them.
import * as api from "../client/apiClient";
import type { CameraPath } from "./cameraPath";
import { capture, inSize, type Size } from "./capture";
import type { Viewer } from "./viewer";

type Video = { fps: number; size: Size };

const PICTURES = 5; // averaged for each frame: the light bounces in films too

/** Returns the path of the video. `onProgress` gets the frames done and the total. */
export async function exportVideo(
  viewer: Viewer,
  cameraPath: CameraPath,
  { fps, size }: Video,
  onProgress: (done: number, total: number) => void,
): Promise<string> {
  const total = Math.max(2, Math.round(cameraPath.seconds * fps));
  const copy = Object.assign(document.createElement("canvas"), size);
  viewer.drive(null);
  return inSize(viewer, size, async () => {
    await api.exportBegin({ fps });
    for (let i = 0; i < total; i++) {
      cameraPath.seek((i / (total - 1)) * cameraPath.seconds);
      viewer.environment.weather.step(1 / fps);
      viewer.life.step(1 / fps);
      if (viewer.life.moving) viewer.environment.refreshShadows();
      const frame = await capture(viewer, copy, "image/jpeg", PICTURES);
      await api.exportFrame(frame); // raw bytes: no JSON, no base64
      onProgress(i + 1, total);
    }
    return api.exportFinish();
  });
}
