// The ways to steer without a keyboard. The arrows are two buttons: see game/controls.ts.
import { byId } from "../dom";
import { SteeringWheel } from "./steeringWheel";
import { Tilt } from "./tilt";

export type Steering = "wheel" | "arrows" | "tilt";

export class TouchSteering {
  private readonly wheel = new SteeringWheel(byId("wheel"));
  private readonly tilt = new Tilt();

  choose(steering: Steering) {
    byId("steer").dataset.with = steering; // touch.css shows the right one
    this.wheel.release();
    this.tilt.enable(steering === "tilt");
  }

  /** -1 to 1, positive to the left. */
  get value() {
    return this.wheel.value || this.tilt.value;
  }
}
