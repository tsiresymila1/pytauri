// macOS stops the frames of a window that another one covers, as when the user talks to the
// agent. While the agent works, a timer takes over.
import type { Viewer } from "../scene/viewer";

const LATE = 40; // milliseconds: then no frame will come
let busy = 0;

export function stayAwake() {
  const frame = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (call) => {
    if (!busy) return frame(call);
    let done = false;
    const once = (time: number) => {
      if (done) return;
      done = true;
      call(time);
    };
    setTimeout(() => once(performance.now()), LATE);
    return frame(once);
  };
}

/** `viewer`: its loop waits for a frame that may never come: it is started again. */
export async function awake<T>(viewer: Viewer, work: () => Promise<T>): Promise<T> {
  busy++;
  viewer.pause();
  viewer.play();
  try {
    return await work();
  } finally {
    busy--;
  }
}
