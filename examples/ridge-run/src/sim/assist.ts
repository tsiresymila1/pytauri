// What the car does for the player: it follows the road and slows down for the bends.
import { angleToRoad, targetSpeed } from "./autopilot";
import { type Car, clamp, type Input } from "./car";
import { ROAD } from "./track";

export type Difficulty = "easy" | "medium" | "hard";

/** `steer`: share of the steering; `margin`: of the speed a bend allows; `brake`: how hard. */
const HELP = {
  easy: { steer: 0.9, margin: 0.92, brake: 1 },
  medium: { steer: 0.2, margin: 1.25, brake: 0.4 },
};
const HELD = 0.08; // of steering: the player is turning
const EDGE = ROAD - 1.2; // metres: where it keeps the car, at most
const MOVING = 3; // m/s

export class Assist {
  private lane = 0; // metres left of the centre, where the player put the car
  private readonly out: Input = { throttle: 0, brake: 0, steer: 0, handbrake: false };

  private readonly difficulty: Difficulty;

  constructor(difficulty: Difficulty) {
    this.difficulty = difficulty;
  }

  /** The input of the player, corrected. */
  correct(car: Car, input: Input): Input {
    if (this.difficulty === "hard") return input;
    const help = HELP[this.difficulty];
    const out = Object.assign(this.out, input);
    if (Math.abs(input.steer) > HELD) this.lane = clamp(car.offset, -EDGE, EDGE);
    // in a slide, or stopped, the player is alone
    if (input.handbrake || car.forward < MOVING) return out;

    const road = clamp(angleToRoad(car, car.forward, this.lane) * 4, -1, 1);
    // the more the player turns, the less it helps: it never fights
    out.steer = clamp(input.steer + road * help.steer * (1 - Math.abs(input.steer)), -1, 1);
    const over = car.forward - targetSpeed(car) * help.margin;
    if (over > 0) out.throttle = 0;
    if (over > 1) out.brake = Math.max(input.brake, help.brake);
    return out;
  }
}
