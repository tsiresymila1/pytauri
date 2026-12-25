// An AI agent works in the window that is on the screen: Python brings its requests here.
import { listen } from "pytauri-next";
import type { App } from "../app";
import * as api from "../client/apiClient";
import { awake } from "../ui/awake";
import { status } from "../ui/dom";
import { controlling } from "./controlling";
import { files, type Openers } from "./files";
import { furnishing } from "./furnishing";
import { looking } from "./looking";
import { visiting } from "./visiting";

type Request = { id: string; tool: string; arguments: Record<string, unknown> };
type Tool = (given: never) => unknown;

export async function letAgentsIn(app: App, open: Openers) {
  const tools: Record<string, Tool> = {
    ...looking(app),
    ...furnishing(app),
    ...controlling(app),
    ...files(app, open),
    ...visiting(app),
  };
  // one after the other: two at once would fight for the camera
  let last: Promise<unknown> = Promise.resolve();
  await listen<Request>("agent", ({ payload }) => {
    last = last.then(() => awake(() => answer(tools, payload)));
  });
}

async function answer(tools: Record<string, Tool>, { id, tool, arguments: given }: Request) {
  const run = Object.hasOwn(tools, tool) ? tools[tool] : null;
  try {
    if (!run) throw new Error(`no such tool: ${tool}`);
    document.body.classList.add("agent");
    const result = await run(given as never);
    await api.agentAnswer({ id, result: (result ?? "done") as never });
  } catch (e) {
    const error = e instanceof Error ? e.message : String(e);
    // it reads why, and tries something else: the user only needs to know that it did not work
    status(`The agent could not: ${error.length > 80 ? `${error.slice(0, 80)}…` : error}`);
    setTimeout(() => status(""), 6000);
    await api.agentAnswer({ id, error });
  } finally {
    document.body.classList.remove("agent");
  }
}
