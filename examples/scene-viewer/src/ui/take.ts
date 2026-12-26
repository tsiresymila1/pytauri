// A film: watch it, then keep it or not. One of the chat is kept already.
import { convertFileSrc } from "pytauri-next";
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import * as api from "../client/apiClient";
import { byId, status } from "./dom";

const dialog = byId<HTMLDialogElement>("take");
const video = byId<HTMLVideoElement>("take-video");

let kept: string | null = null;

/** `path`: where it is kept already. */
export function showTake(file: string, path: string | null = null) {
  kept = path;
  byId("take-drop").textContent = path ? "Close" : "Do not keep";
  byId("take-keep").textContent = path ? "Save a copy…" : "Save the film…";
  video.src = convertFileSrc(file);
  dialog.showModal();
  video.play().catch(() => {}); // some systems have no reader for MP4: it can still be saved
}

function close() {
  dialog.close();
  video.removeAttribute("src");
  video.load();
}

dialog.onclose = () => video.pause();
byId("take-drop").onclick = close;
byId("take-keep").onclick = async () => {
  try {
    const path = await save({
      defaultPath: "film.mp4",
      filters: [{ name: "MP4 video", extensions: ["mp4"] }],
    });
    if (!path) return;
    const saved = await api.filmKeep({ path, film: kept });
    close();
    status("Film saved.");
    await revealItemInDir(saved);
  } catch (e) {
    status(`The film was not saved: ${e}`);
  }
};
