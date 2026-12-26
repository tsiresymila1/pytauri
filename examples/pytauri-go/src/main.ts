import { pyInvoke } from "pytauri-next";
import "./style.css";

// written by hand: `gen-ts` imports `pytauri_go`, which must not import its commands
type App = { name: string; address: string };
type Home = { recent: App[]; link: string | null; versions: string };
const api = {
  home: () => pyInvoke<Home>("home"),
  scan: () => pyInvoke<string | null>("scan"),
  openApp: (address: string) => pyInvoke<null>("open_app", address),
  clearRecent: () => pyInvoke<null>("clear_recent"),
};

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const address = $<HTMLInputElement>("address");

function say(text: string, kind: "info" | "busy" | "error" = "info") {
  $("status").textContent = text;
  $("status").className = kind;
  $("status").hidden = !text;
}

/** One thing at a time: the page waits for the end of `action`. */
async function busy(action: () => Promise<void>) {
  document.body.inert = true;
  try {
    await action();
  } catch (e) {
    say(e instanceof Error ? e.message : String(e), "error");
    scrollTo({ top: 0 });
  } finally {
    document.body.inert = false;
  }
}

async function open(target: string, name = "the app") {
  say(`Opening ${name}… The first time may take a minute.`, "busy");
  scrollTo({ top: 0 });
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
  address.blur(); // the keyboard hides the message
  busy(() => open(address.value));
};

$("clear").onclick = () =>
  busy(async () => {
    await api.clearRecent();
    $("recent").hidden = true;
  });

function row(app: App) {
  const text = document.createElement("span");
  const where = document.createElement("small");
  where.textContent = app.address.split("/")[0];
  text.append(app.name, where);
  const button = document.createElement("button");
  button.className = "row";
  button.append(text, document.querySelector(".chevron")!.cloneNode(true));
  button.onclick = () => busy(() => open(app.address, app.name));
  const item = document.createElement("li");
  item.append(button);
  return item;
}

api.home().then(({ recent, link, versions }) => {
  $("versions").textContent = versions;
  $("recent").hidden = recent.length === 0;
  $("apps").append(...recent.map(row));
  if (link) {
    address.value = link;
    $<HTMLDetailsElement>("manual").open = true;
    const host = link.split(":")[0];
    say(
      host === "127.0.0.1" // `go --usb`
        ? "Press Connect to open the app of the computer at the end of the cable."
        : `Press Connect to open the app of ${host}, if it is your computer.`,
    );
  }
}, (e) => say(String(e), "error"));
