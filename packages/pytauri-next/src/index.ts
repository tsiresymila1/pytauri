/**
 * The frontend API of pytauri-next apps: call Python, listen to its events.
 *
 * ```ts
 * import { pyInvoke, Channel, listen } from "pytauri-next";
 * import { getCurrentWindow } from "pytauri-next/window";
 * import { open } from "pytauri-next/dialog";
 * ```
 *
 * @module
 */

export { pyInvoke, pyInvokeBinary } from "tauri-plugin-pytauri-next-api";
export {
  Channel,
  invoke,
  convertFileSrc,
  isTauri as isApp,
  type InvokeArgs,
  type InvokeOptions,
} from "@tauri-apps/api/core";
export {
  listen,
  once,
  emit,
  emitTo,
  type Event,
  type EventCallback,
  type UnlistenFn,
} from "@tauri-apps/api/event";
