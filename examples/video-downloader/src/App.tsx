import { useEffect, useState, type FormEvent } from "react";
import { Channel, pyInvoke } from "pytauri-next";
import { checkForUpdate, type AppUpdate } from "pytauri-next/updater";
import "./App.css";

type Tools = { ffmpeg: boolean; js: boolean };
type VideoInfo = {
  title: string;
  uploader: string | null;
  duration: number | null;
  thumbnail: string | null;
  site: string;
};
type Progress = {
  status: "downloading" | "processing" | "finished";
  percent: number;
  speed: number | null;
  eta: number | null;
};
type Mode = "video" | "audio";
type Browser = "" | "chrome" | "firefox" | "safari" | "edge" | "brave";

const duration = (s: number) =>
  `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const speed = (bps: number) =>
  bps > 1e6 ? `${(bps / 1e6).toFixed(1)} MB/s` : `${(bps / 1e3).toFixed(0)} kB/s`;

export default function App() {
  const [tools, setTools] = useState<Tools>();
  const [url, setUrl] = useState("");
  const [video, setVideo] = useState<VideoInfo>();
  const [mode, setMode] = useState<Mode>("video");
  const [browser, setBrowser] = useState<Browser>("");
  const [progress, setProgress] = useState<Progress>();
  const [file, setFile] = useState<string>();
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [update, setUpdate] = useState<AppUpdate | null>(null);
  const [updating, setUpdating] = useState<number | null | false>(false);

  useEffect(() => {
    pyInvoke<Tools>("tools").then(setTools);
    checkForUpdate().then(setUpdate); // null: up to date, offline or no release yet
  }, []);

  async function installUpdate() {
    setUpdating(null);
    await run(() => update!.install(setUpdating)); // restarts the app when done
    setUpdating(false);
  }

  async function run<T>(task: () => Promise<T>) {
    setBusy(true);
    setError(undefined);
    try {
      return await task();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  async function lookUp(e: FormEvent) {
    e.preventDefault();
    setVideo(undefined);
    setProgress(undefined);
    setFile(undefined);
    setVideo(await run(() => pyInvoke<VideoInfo>("info", { url, browser: browser || null })));
  }

  async function download() {
    setFile(undefined);
    // progress is pushed by Python through this channel while downloading
    const channel = new Channel<Progress>(setProgress);
    setFile(
      await run(() =>
        pyInvoke<string>("download", { url, mode, channel, browser: browser || null }),
      ),
    );
  }

  return (
    <main className="app">
      <h1>Video Downloader</h1>
      <p className="hint">
        Python + yt-dlp, packaged with pytauri-next. Only download videos you have the right to.
      </p>

      <form className="row" onSubmit={lookUp}>
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://www.youtube.com/watch?v=..."
          aria-label="Video URL"
        />
        <button type="submit" disabled={busy || !url}>
          Look up
        </button>
      </form>

      <label className="row hint">
        Cookies from
        <select value={browser} onChange={(e) => setBrowser(e.target.value as Browser)}>
          <option value="">no browser</option>
          <option value="chrome">Chrome</option>
          <option value="firefox">Firefox</option>
          <option value="safari">Safari</option>
          <option value="edge">Edge</option>
          <option value="brave">Brave</option>
        </select>
        for sites that ask to sign in (e.g. YouTube&apos;s bot check)
      </label>

      {tools && (!tools.ffmpeg || !tools.js) && (
        <p className="hint">
          {!tools.ffmpeg && "Install ffmpeg for the best quality (HD). "}
          {!tools.js && "Install deno or node to download from YouTube."}
        </p>
      )}

      {update && (
        <p className="hint">
          Version {update.version} is available.{" "}
          <button onClick={installUpdate} disabled={updating !== false}>
            {updating === false
              ? "Update and restart"
              : `Updating… ${updating === null ? "" : `${Math.round(updating)} %`}`}
          </button>
        </p>
      )}

      {error && <p className="error">{error}</p>}

      {video && (
        <section className="card">
          {video.thumbnail && <img src={video.thumbnail} alt="" />}
          <div>
            <h2>{video.title}</h2>
            <p>
              {[video.site, video.uploader, video.duration && duration(video.duration)]
                .filter(Boolean)
                .join(" · ")}
            </p>
            <div className="row">
              <select className="mode" value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
                <option value="video">Video (mp4)</option>
                <option value="audio">Audio only (m4a)</option>
              </select>
              <button onClick={download} disabled={busy}>
                Download
              </button>
            </div>
          </div>
        </section>
      )}

      {progress && (
        <section>
          <progress max={100} value={progress.percent} />
          <p className="hint">
            {progress.status === "downloading" &&
              `${progress.percent.toFixed(1)}%` +
                (progress.speed ? ` · ${speed(progress.speed)}` : "") +
                (progress.eta != null ? ` · ${progress.eta}s left` : "")}
            {progress.status === "processing" && "Processing…"}
            {progress.status === "finished" && "Done"}
          </p>
        </section>
      )}

      {file && (
        <p className="row">
          <span className="file">{file}</span>
          <button onClick={() => run(() => pyInvoke("reveal", { path: file }))}>Show</button>
        </p>
      )}
    </main>
  );
}
