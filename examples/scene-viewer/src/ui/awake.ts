// macOS stops the frames of a window that is covered, or when the screen is locked, as when
// the user leaves an agent at work. While there is work, a timer takes over.
const LATE = 40; // milliseconds: then no frame will come

const waiting = new Set<() => void>();
let busy = 0;

/** To call first: whoever asks for a frame from now on can be served by the timer. */
export function watchFrames() {
  const frame = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (call) => {
    const once = () => {
      if (waiting.delete(once)) call(performance.now());
    };
    waiting.add(once);
    if (busy) setTimeout(once, LATE);
    return frame(once);
  };
}

/** Frames come until the end of the work, whatever the window is. */
export async function awake<T>(work: () => Promise<T>): Promise<T> {
  busy++;
  // those who were already waiting for a frame may have waited for long
  for (const once of [...waiting]) setTimeout(once, LATE);
  try {
    return await work();
  } finally {
    busy--;
  }
}
