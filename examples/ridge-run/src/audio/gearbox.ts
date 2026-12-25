// Six gears and a clutch: from the speed of the car to the speed of its engine. Only for
// the ears, the physics does not know about gears.
const IDLE = 900; // rpm
export const LIMIT = 7500;
const TOP = [13, 21, 30, 40, 51, 64]; // m/s at the limit, in each gear
const SHIFT = 0.16; // seconds without power

export class Gearbox {
  rpm = IDLE;
  /** 0 to 1: how hard the engine pulls. */
  load = 0;
  gear = 0; // 0 is the first
  private shifting = 0; // seconds left

  /** Returns whether it has just changed gear. */
  update(speed: number, throttle: number, dt: number): boolean {
    const changed = this.choose(speed, throttle);
    this.shifting = changed ? SHIFT : Math.max(0, this.shifting - dt);
    // starting, the clutch slips: the engine turns faster than the wheels ask
    const clutch = this.gear === 0 ? IDLE + throttle * 2300 : IDLE;
    const wanted = Math.min(LIMIT, Math.max(clutch, this.at(speed, this.gear)));
    this.rpm += (wanted - this.rpm) * (1 - Math.exp(-dt * 14));
    const pull = this.shifting > 0 ? 0 : throttle;
    this.load += (pull - this.load) * (1 - Math.exp(-dt * (pull > this.load ? 12 : 22)));
    return changed;
  }

  private at = (speed: number, gear: number) => (speed / TOP[gear]) * LIMIT;

  /** Late when the driver pushes, early when he does not. */
  private choose(speed: number, throttle: number) {
    if (this.shifting > 0) return false;
    const [up, down] = throttle > 0.5 ? [7100, 3900] : [4600, 2300];
    const rpm = this.at(speed, this.gear);
    const before = this.gear;
    if (rpm > up && this.gear < TOP.length - 1) this.gear++;
    else if (this.gear > 0 && rpm < down && this.at(speed, this.gear - 1) < up * 0.92) this.gear--;
    return this.gear !== before;
  }
}
