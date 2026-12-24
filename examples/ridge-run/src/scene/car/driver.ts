// The driver: hands on the wheel, arms that follow, eyes towards the bend.
import * as THREE from "three/webgpu";

const LOCK = 1.35; // radians of the steering wheel at full lock
const GRIP = 0.172; // same as in tools/car/driver.py
// lengths of the arm, same as in tools/car/driver.py
const UPPER = 0.29;
const FORE = 0.27;

type Arm = {
  shoulder: THREE.Vector3;
  grip: THREE.Vector3;
  upper: THREE.Object3D;
  fore: THREE.Object3D;
};

const FORWARD = new THREE.Vector3(0, 0, 1);
const AXIS = new THREE.Vector3(0, 0, 1);
const DOWN = new THREE.Vector3(0, -1, 0);

export class Driver {
  private readonly wheel: THREE.Object3D;
  private readonly straight: THREE.Quaternion; // the steering wheel, not turned
  private readonly head: THREE.Object3D;
  private readonly arms: Arm[];

  /** `body`: the car, with the parts modelled by tools/car/driver.py. */
  constructor(body: THREE.Object3D) {
    const find = (name: string) => body.getObjectByName(name)!;
    this.wheel = find("steering");
    this.straight = this.wheel.quaternion.clone();
    this.head = find("helmet");
    const [upper, fore] = [find("upper_arm"), find("forearm")];
    // the wheel faces the driver: its x goes to his right
    this.arms = [
      {
        shoulder: find("shoulder_left").position,
        grip: new THREE.Vector3(-GRIP, 0, 0),
        upper,
        fore,
      },
      {
        shoulder: find("shoulder_right").position,
        grip: new THREE.Vector3(GRIP, 0, 0),
        upper: upper.clone(),
        fore: fore.clone(),
      },
    ];
    body.add(this.arms[1].upper, this.arms[1].fore);
    this.steer(0);
  }

  showHead(visible: boolean) {
    this.head.visible = visible;
  }

  /** -1 to 1, positive to the left. */
  steer(amount: number) {
    this.wheel.quaternion.copy(this.straight);
    this.wheel.rotateOnAxis(AXIS, amount * LOCK);
    this.wheel.updateMatrix();
    this.head.rotation.set(0.04, amount * 0.35, -amount * 0.08);
    for (const arm of this.arms) reach(arm, arm.grip.clone().applyMatrix4(this.wheel.matrix));
  }
}

/** Bend the elbow, downwards, so that the arm ends in the hand. */
function reach({ shoulder, upper, fore }: Arm, hand: THREE.Vector3) {
  const line = hand.clone().sub(shoulder);
  const distance = Math.min(line.length(), UPPER + FORE - 0.001);
  line.normalize();
  const along = (UPPER ** 2 - FORE ** 2 + distance ** 2) / (2 * distance);
  const aside = Math.sqrt(Math.max(0, UPPER ** 2 - along ** 2));
  const bend = DOWN.clone().addScaledVector(line, -DOWN.dot(line)).normalize();
  const elbow = shoulder.clone().addScaledVector(line, along).addScaledVector(bend, aside);
  point(upper, shoulder, elbow);
  point(fore, elbow, hand);
}

function point(part: THREE.Object3D, from: THREE.Vector3, to: THREE.Vector3) {
  part.position.copy(from);
  part.quaternion.setFromUnitVectors(FORWARD, to.clone().sub(from).normalize());
}
