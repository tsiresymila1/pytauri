// the typed client generated from the Python commands (`pytauri-next gen-ts`)
import * as api from "./client/apiClient";
import { on } from "./client/events";
import "./style.css";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const say = (text: unknown) => ($("status").textContent = String(text));

api.device().then(({ android, model, battery }) => {
  $("device").textContent = battery === null ? model : `${model}, battery ${battery}%`;
  if (!android) say("Run `pytauri-next android dev` to use the sensors of a phone.");
}, say);

// the speeds of the gyroscope, added up: how far the phone turned since the start
const angle = { x: 0, y: 0, z: 0 };
let last = 0;
let turning = false;

on("rotation", ({ payload }) => {
  const now = performance.now();
  const dt = Math.min(0.1, (now - last) / 1000);
  last = now;
  for (const axis of ["x", "y", "z"] as const) {
    angle[axis] += payload[axis] * dt * (180 / Math.PI);
    $(axis).textContent = `${payload[axis].toFixed(2)} rad/s`;
  }
  $("card").style.transform =
    `rotateX(${-angle.x}deg) rotateY(${angle.y}deg) rotateZ(${-angle.z}deg)`;
});

$("gyroscope").onclick = async () => {
  try {
    await (turning ? api.stopGyroscope() : api.startGyroscope());
    turning = !turning;
    Object.assign(angle, { x: 0, y: 0, z: 0 });
    $("card").style.transform = "";
    $("gyroscope").textContent = turning ? "Stop the gyroscope" : "Start the gyroscope";
    say("");
  } catch (e) {
    say(e);
  }
};

$("photo").onclick = async () => {
  try {
    say("");
    const jpeg = await api.photo();
    const picture = $<HTMLImageElement>("picture");
    URL.revokeObjectURL(picture.src);
    picture.src = URL.createObjectURL(new Blob([jpeg], { type: "image/jpeg" }));
    picture.hidden = false;
  } catch (e) {
    say(e);
  }
};
