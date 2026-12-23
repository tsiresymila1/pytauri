export * from "@tauri-apps/plugin-updater";

import { relaunch } from "@tauri-apps/plugin-process";
import { check, type CheckOptions, type DownloadEvent } from "@tauri-apps/plugin-updater";

/** A newer version of the app, ready to install. */
export interface AppUpdate {
  /** The new version, e.g. `"1.2.0"`. */
  version: string;
  /**
   * The release notes: `PYTAURI_NEXT_UPDATER_NOTES` at build time, else the version's
   * section of the app's `CHANGELOG.md`.
   */
  notes?: string;
  /** When the version was published (ISO 8601). */
  date?: string;
  /**
   * Download, install, then restart the app on the new version.
   *
   * @param onProgress - Called while downloading, with the percentage done
   * (`null` when the server does not tell the size).
   */
  install(onProgress?: (percent: number | null) => void): Promise<void>;
  /**
   * Download the update without installing it, e.g. in the background while the user
   * works; then offer to {@link AppUpdate.restart}.
   */
  download(onProgress?: (percent: number | null) => void): Promise<void>;
  /** Install the update {@link AppUpdate.download | downloaded} before, and restart. */
  restart(): Promise<void>;
}

/** Turns the updater's download events into a percentage. */
function progress(onProgress?: (percent: number | null) => void) {
  let total = 0;
  let done = 0;
  return (event: DownloadEvent) => {
    if (event.event === "Started") total = event.data.contentLength ?? 0;
    if (event.event === "Progress") {
      done += event.data.chunkLength;
      onProgress?.(total ? Math.min(100, (100 * done) / total) : null);
    }
  };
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
 *
 * // or: download in the background, then offer a restart
 * await update.download();
 * showBanner(`Version ${update.version} is ready`, () => update.restart());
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
    date: update.date,
    async install(onProgress) {
      await update.downloadAndInstall(progress(onProgress));
      await relaunch();
    },
    async download(onProgress) {
      await update.download(progress(onProgress));
    },
    async restart() {
      await update.install();
      await relaunch();
    },
  };
}
