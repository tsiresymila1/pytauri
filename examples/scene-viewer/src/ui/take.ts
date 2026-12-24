// A film that was just made: watch it, then keep it or not.
import { convertFileSrc } from "pytauri-next";
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import * as api from "../client/apiClient";
import { byId, status } from "./dom";

const dialog = byId<HTMLDialogElement>("take");
const video = byId<HTMLVideoElement>("take-video");

export function showTake(file: string) {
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
    const kept = await api.filmKeep({ path });
    close();
    status("Film saved.");
    await revealItemInDir(kept);
  } catch (e) {
    status(`The film was not saved: ${e}`);
  }
};
