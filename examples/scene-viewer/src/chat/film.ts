// A film that the agent made: its first picture, that opens it.
import { convertFileSrc } from "pytauri-next";
import * as api from "../client/apiClient";
import { h } from "../ui/dom";
import { icon } from "../ui/icons";
import { showTake } from "../ui/take";

/** `onSize`: its height is known. */
export function filmOf(path: string, onSize: () => void): HTMLElement {
  const video = h("video", { muted: true, playsInline: true, preload: "auto" });
  const button = h("button", { type: "button", title: "Watch the film" }, video, icon("play", 22));
  const place = h("div", { className: "pictures film" }, button);
  video.onloadedmetadata = () => {
    video.currentTime = Math.min(1, video.duration / 2); // the first ones are often empty
    onSize();
  };
  const show = async () => {
    const file = await api.filmShow({ path });
    video.src = convertFileSrc(file);
    button.onclick = () => showTake(file, path);
  };
  show().catch(() => place.remove()); // it was moved: the row still tells its name
  return place;
}
