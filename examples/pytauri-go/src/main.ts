import { pyInvoke } from "pytauri-next";
import "./style.css";

// written by hand: `gen-ts` imports `pytauri_go`, which must not import its commands
type App = { name: string; address: string };
const api = {
  home: () => pyInvoke<{ recent: App[]; link: string | null }>("home"),
  scan: () => pyInvoke<string | null>("scan"),
  openApp: (address: string) => pyInvoke<null>("open_app", address),
};

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const address = $<HTMLInputElement>("address");

function say(text: string, error = false) {
  $("status").textContent = text;
  $("status").classList.toggle("error", error);
}

/** One thing at a time: the buttons wait for the end of `action`. */
async function busy(action: () => Promise<void>) {
  const buttons = document.querySelectorAll("button");
  buttons.forEach((b) => (b.disabled = true));
  try {
    await action();
  } catch (e) {
    say(e instanceof Error ? e.message : String(e), true);
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}

async function open(target: string) {
  address.value = target;
  say("Getting the app from the computer. The first time, it may take a minute.");
  await api.openApp(target); // then the app starts again, with the other one
}

$("scan").onclick = () =>
  busy(async () => {
    say("");
    const found = await api.scan();
    if (found) await open(found);
  });

$("form").onsubmit = (e) => {
  e.preventDefault();
  busy(() => open(address.value));
};

api.home().then(({ recent, link }) => {
  if (link) {
    address.value = link;
    const host = link.split(":")[0];
    say(
      host === "127.0.0.1" // `go --usb`
        ? "Open the app of the computer at the end of the cable?"
        : `Open the app of ${host}? Only if it is your computer.`,
    );
  }
  $("recent").hidden = recent.length === 0;
  for (const app of recent) {
    const button = document.createElement("button");
    const where = document.createElement("small");
    where.textContent = app.address.split(":")[0];
    button.append(app.name, where);
    button.onclick = () => busy(() => open(app.address));
    const item = document.createElement("li");
    item.append(button);
    $("apps").append(item);
  }
}, (e) => say(String(e), true));
