// A picture of the conversation, large: arrows for the others, and a file of it.
import { save } from "pytauri-next/dialog";
import * as api from "../client/apiClient";
import { byId, status } from "../ui/dom";

let shown: string[] = [];
let at = 0;

export function enlarge(images: string[], first: number) {
  shown = images;
  show(first);
  byId<HTMLDialogElement>("large").showModal();
}

export function connectLightbox() {
  const box = byId<HTMLDialogElement>("large");
  byId("large-close").onclick = () => box.close();
  byId("large-save").onclick = () => void keep();
  byId("large-before").onclick = () => show(at - 1);
  byId("large-after").onclick = () => show(at + 1);
  box.onclick = (e) => e.target === box && box.close();
  box.onkeydown = (e) => {
    e.stopPropagation(); // the arrows also walk
    if (e.key === "ArrowLeft") show(at - 1);
    else if (e.key === "ArrowRight") show(at + 1);
  };
}

function show(i: number) {
  at = (i + shown.length) % shown.length;
  byId<HTMLImageElement>("large-image").src = shown[at];
  const alone = shown.length < 2;
  byId("large-before").hidden = byId("large-after").hidden = alone;
  byId("large-count").textContent = alone ? "" : `${at + 1} / ${shown.length}`;
}

async function keep() {
  const kind = /^data:image\/(\w+)/.exec(shown[at])?.[1] === "png" ? "png" : "jpg";
  const path = await save({
    defaultPath: `picture.${kind}`,
    filters: [{ name: "Picture", extensions: [kind] }],
  });
  if (!path) return;
  try {
    const bytes = Uint8Array.from(atob(shown[at].split(",")[1]), (c) => c.charCodeAt(0));
    await api.photoSave(bytes.buffer, { headers: { "x-path": encodeURIComponent(path) } });
    status("Picture saved.");
  } catch (e) {
    status(String(e));
  }
}
