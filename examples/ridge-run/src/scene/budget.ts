// What a frame may cost. Measured on a Pixel 6: the number of pixels hardly counts there, the
// antialiasing, the triangles and the extra pictures (mirrors, shadows) do; and it gets hot.
import { PHONE } from "../ui/layout";

type Budget = {
  pixels: number; // drawn at scale 1: full screen costs the same as a window
  minScale: number; // of the resolution, when frames are late
  samples: number; // for one pixel: antialiasing
  shadowMap: number; // pixels, on each side
  mirrorEvery: number; // frames
  /** From outside: the mirrors live, and the steering wheel behind the glass. */
  cabinFromOutside: boolean;
};

const COMPUTER: Budget = {
  pixels: 1_600_000,
  minScale: 0.65,
  samples: 4,
  shadowMap: 2048,
  mirrorEvery: 2,
  cabinFromOutside: true,
};

const POCKET: Budget = {
  pixels: 1_100_000,
  minScale: 0.75,
  samples: 0,
  shadowMap: 1024,
  mirrorEvery: 3,
  cabinFromOutside: false,
};

export const BUDGET = PHONE ? POCKET : COMPUTER;
