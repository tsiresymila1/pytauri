// the typed client generated from the Python commands (`pytauri-next gen-ts`)
import * as api from "./client/apiClient";
import { on } from "./client/events";
import "./style.css";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const say = (text: unknown) => ($("status").textContent = String(text));

api.about().then(({ model, battery, walking }) => {
  $("device").textContent =
    battery === null ? model : `${model}, battery ${Math.round(battery * 100)}%`;
  showWalk(walking);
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

// a service of Android: it goes on when the app is closed
let walking = false;

function showWalk(on: boolean, seconds = 0) {
  walking = on;
  $("walk").textContent = on ? `Stop the walk (${seconds} s)` : "Start a walk";
}

on("walked", ({ payload }) => showWalk(payload.seconds < 30, payload.seconds));

$("walk").onclick = async () => {
  try {
    await (walking ? api.stopWalk() : api.startWalk());
    showWalk(!walking);
  } catch (e) {
    say(e);
  }
};

$<HTMLInputElement>("remind").onchange = (e) =>
  api.remind((e.target as HTMLInputElement).checked).catch(say);
