export * from "@tauri-apps/plugin-updater";

import { relaunch } from "@tauri-apps/plugin-process";
import { check, type CheckOptions } from "@tauri-apps/plugin-updater";

/** A newer version of the app, ready to install. */
export interface AppUpdate {
  /** The new version, e.g. `"1.2.0"`. */
  version: string;
  /** The release notes (`PYTAURI_NEXT_UPDATER_NOTES` at build time). */
  notes?: string;
  /**
   * Download, install, then restart the app on the new version.
   *
   * @param onProgress - Called while downloading, with the percentage done
   * (`null` when the server does not tell the size).
   */
  install(onProgress?: (percent: number | null) => void): Promise<void>;
}

/**
 * Check whether a newer version of the app is published.
 *
 * Resolves to `null` when the app is up to date, and also when the check fails
 * (offline, no release yet): an update is never worth an error at startup.
 *
 * ```ts
 * import { checkForUpdate } from "pytauri-next/updater";
 *
 * const update = await checkForUpdate();
 * if (update && confirm(`Install version ${update.version}?`)) {
 *   await update.install((percent) => console.log(percent));
 * }
 * ```
 *
 * Needs the `updater` and `process` plugins (`pytauri-next add updater`,
 * `pytauri-next add process`).
 */
export async function checkForUpdate(options?: CheckOptions): Promise<AppUpdate | null> {
  const update = await check(options).catch(() => null);
  if (!update) return null;
  return {
    version: update.version,
    notes: update.body,
    async install(onProgress) {
      let total = 0;
      let done = 0;
      await update.downloadAndInstall((event) => {
        if (event.event === "Started") total = event.data.contentLength ?? 0;
        if (event.event === "Progress") {
          done += event.data.chunkLength;
          onProgress?.(total ? Math.min(100, (100 * done) / total) : null);
        }
      });
      await relaunch();
    },
  };
}
