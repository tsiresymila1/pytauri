// Video export: each frame is drawn here and sent to Python, which encodes them.
import * as api from "../client/apiClient";
import { capture, inSize, type Size } from "./capture";
import type { Viewer } from "./viewer";

/** Puts the camera where it is at any time. */
type Flight = {
  readonly seconds: number;
  seek(time: number): void;
  /** Moves while a picture is taken, as with a real camera: a turn looks smooth. */
  readonly blurred?: boolean;
};
/** `quick`: the light does not bounce, as in the view while it moves. */
type Video = { fps: number; size: Size; quick?: boolean };

const SHUTTER = 0.5; // of the time of a frame, it is open
const PICTURES = 5; // averaged for each frame: the light bounces in films too
const FAST = 3; // the same over 30 frames per second: the eye averages them too

/** Returns the path of the video. `onProgress` gets the frames done and the total. */
export async function exportVideo(
  viewer: Viewer,
  flight: Flight,
  { fps, size, quick }: Video,
  onProgress: (done: number, total: number) => void,
): Promise<string> {
  const total = Math.max(2, Math.round(flight.seconds * fps));
  const copies = [0, 1].map(() => Object.assign(document.createElement("canvas"), size));
  viewer.drive(null);
  return inSize(viewer, size, async () => {
    await api.exportBegin({ fps });
    let sent: Promise<unknown> = Promise.resolve();
    for (let i = 0; i < total; i++) {
      const time = (i / (total - 1)) * flight.seconds;
      flight.seek(time);
      viewer.environment.weather.step(1 / fps);
      viewer.life.step(1 / fps);
      if (viewer.life.moving) viewer.environment.refreshShadows();
      const pictures = quick ? 0 : fps > 30 ? FAST : PICTURES;
      const frame = capture(viewer, copies[i % 2], "image/jpeg", pictures, (part) => {
        if (flight.blurred) flight.seek(time + (part * SHUTTER) / fps);
      });
      await sent; // while one frame is encoded and sent, the next one is drawn
      sent = frame.then((bytes) => api.exportFrame(bytes)); // raw: no JSON, no base64
      sent.catch(() => {}); // told by the next `await`
      onProgress(i + 1, total);
    }
    await sent;
    return api.exportFinish();
  });
}
