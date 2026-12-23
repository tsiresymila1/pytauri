import { useEffect, useRef, useState, type FormEvent } from "react";
import { Channel, pyInvoke } from "pytauri-next";
import { checkForUpdate, type AppUpdate } from "pytauri-next/updater";
import "./App.css";

// --- types of the Python commands -------------------------------------------------

type Tools = { ffmpeg: boolean; js: boolean };
type Browser = "" | "chrome" | "firefox" | "safari" | "edge" | "brave";
type Quality = "best" | "2160" | "1440" | "1080" | "720" | "480" | "360" | "audio";
type Card = {
  id: string;
  url: string;
  title: string;
  channel: string | null;
  duration: number | null;
  views: number | null;
  thumbnail: string;
};
type Video = {
  id: string;
  title: string;
  channel: string | null;
  duration: number | null;
  views: number | null;
  likes: number | null;
  uploaded: string | null;
  description: string;
  thumbnail: string | null;
  site: string;
  qualities: Quality[];
  stream: string | null;
};
type Progress = {
  status: "downloading" | "processing" | "finished";
  percent: number;
  speed: number | null;
  eta: number | null;
};
type Download = {
  key: string;
  card: Card;
  quality: Quality;
  state: "running" | "done" | "failed" | "cancelled";
  progress?: Progress;
  file?: string;
  error?: string;
};
type View = { name: "home" } | { name: "watch"; card: Card } | { name: "downloads" } | { name: "history" };

// --- formatting ----------------------------------------------------------------

const clock = (s: number) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(Math.floor(s % 60)).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
};
const compact = new Intl.NumberFormat("en", { notation: "compact" });
const views = (n: number) => `${compact.format(n)} views`;
const ago = (iso: string) => {
  const days = (Date.now() - new Date(iso).getTime()) / 86_400_000;
  for (const [unit, size] of [["year", 365], ["month", 30], ["week", 7], ["day", 1]] as const) {
    const n = Math.floor(days / size);
    if (n >= 1) return `${n} ${unit}${n > 1 ? "s" : ""} ago`;
  }
  return "today";
};
const speed = (bps: number) =>
  bps > 1e6 ? `${(bps / 1e6).toFixed(1)} MB/s` : `${(bps / 1e3).toFixed(0)} kB/s`;
const qualityLabel = (q: Quality) =>
  q === "best" ? "Best quality" : q === "audio" ? "Audio only" : `${q}p`;
const initial = (name: string | null) => (name?.trim()[0] ?? "?").toUpperCase();
// a stable color per channel, for its avatar
const hue = (name: string | null) =>
  [...(name ?? "")].reduce((h, c) => (h * 31 + c.charCodeAt(0)) % 360, 7);
// kept between runs by the store plugin (`[plugins.store]` in app.toml)
const LIBRARY = "library.json";
const saveLibrary = (key: string, value: unknown) =>
  pyInvoke("store:set", { path: LIBRARY, key, value }).catch(() => {});
const TOPICS = ["All", "Music", "Lo-fi", "Podcasts", "Python", "Cooking", "Live concerts", "Documentaries", "Gaming"];

// --- icons (Material-style outlines) -----------------------------------------------

const Icon = ({ d, size = 24 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d={d} />
  </svg>
);
const I = {
  menu: "M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z",
  search: "M20.87 20.17l-5.59-5.59A7 7 0 1 0 14.58 15.28l5.59 5.59.7-.7zM10 16a6 6 0 1 1 0-12 6 6 0 0 1 0 12z",
  home: "M4 21V10.08l8-6.96 8 6.96V21h-6v-6h-4v6H4z",
  download: "M17 18v1H6v-1h11zm-.5-6.6-.7-.7-3.8 3.7V4h-1v10.4l-3.8-3.8-.7.7 5 5 5-4.9z",
  back: "M21 11H6.83l5.59-5.59L11 4l-8 8 8 8 1.41-1.41L6.83 13H21z",
  folder: "M10 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z",
  history: "M14 12h-2V7h1.5v4.25l3.5 2.08-.75 1.23zm-1-9a9 9 0 0 0-9 9H1l3.89 3.89.07.14L9 12H6a7 7 0 1 1 2.05 4.95l-1.42 1.42A9 9 0 1 0 13 3z",
  close: "M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
  check: "M9 16.17 4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z",
};

// --- app -----------------------------------------------------------------------

export default function App() {
  const [view, setView] = useState<View>({ name: "home" });
  const [query, setQuery] = useState("");
  const [searched, setSearched] = useState("");
  const [results, setResults] = useState<Card[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string>();
  const [browser, setBrowser] = useState<Browser>("");
  const [tools, setTools] = useState<Tools>();
  const [downloads, setDownloads] = useState<Download[]>([]);
  const [update, setUpdate] = useState<AppUpdate | null>(null);
  // the update downloads in the background; then a button offers to restart
  const [updateReady, setUpdateReady] = useState(false);
  const [restarting, setRestarting] = useState(false);
  const [notesOpen, setNotesOpen] = useState(false);
  const [guide, setGuide] = useState(true);
  const [history, setHistory] = useState<Card[]>([]);
  const loaded = useRef(false);

  useEffect(() => {
    pyInvoke<Tools>("tools").then(setTools);
    checkForUpdate().then(async (found) => { // null: up to date, offline or no release yet
      if (!found) return;
      setUpdate(found);
      await found.download().then(() => setUpdateReady(true), () => {});
    });
    search("Music"); // something to watch on the home page
    Promise.all([
      pyInvoke<Download[] | null>("store:get", { path: LIBRARY, key: "downloads" }),
      pyInvoke<Card[] | null>("store:get", { path: LIBRARY, key: "history" }),
    ])
      .then(([saved, watched]) => {
        if (saved) setDownloads((list) => [...list, ...saved.filter((d) => !list.some((x) => x.key === d.key))]);
        if (watched) setHistory(watched);
      })
      .finally(() => (loaded.current = true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // finished downloads and the history survive a restart (not the running ones)
  useEffect(() => {
    if (loaded.current) saveLibrary("downloads", downloads.filter((d) => d.state !== "running"));
  }, [downloads]);
  useEffect(() => {
    if (loaded.current) saveLibrary("history", history);
  }, [history]);

  async function search(text: string, e?: FormEvent) {
    e?.preventDefault();
    const q = text.trim();
    if (!q) return;
    // a link opens that video directly
    if (/^https?:\/\//.test(q)) {
      const id = new URL(q).searchParams.get("v") ?? q;
      return setView({
        name: "watch",
        card: { id, url: q, title: "", channel: null, duration: null, views: null, thumbnail: "" },
      });
    }
    setView({ name: "home" });
    setSearching(true);
    setError(undefined);
    try {
      setResults(await pyInvoke<Card[]>("search", { query: q, browser: browser || null }));
      setSearched(q);
    } catch (err) {
      setError(String(err));
    } finally {
      setSearching(false);
    }
  }

  function patch(key: string, change: Partial<Download>) {
    setDownloads((list) => list.map((d) => (d.key === key ? { ...d, ...change } : d)));
  }

  async function download(card: Card, quality: Quality) {
    const key = `${card.id}-${quality}`;
    if (downloads.some((d) => d.key === key && d.state === "running")) return;
    setDownloads((list) => [
      { key, card, quality, state: "running" },
      ...list.filter((d) => d.key !== key),
    ]);
    // Python pushes the progress through this channel while it downloads
    const channel = new Channel<Progress>((progress) => patch(key, { progress }));
    try {
      const file = await pyInvoke<string>("download", {
        id: key, url: card.url, quality, channel, browser: browser || null,
      });
      patch(key, { state: "done", file });
    } catch (err) {
      const message = String(err);
      patch(key, message === "cancelled" ? { state: "cancelled" } : { state: "failed", error: message });
    }
  }
  const cancel = (key: string) => pyInvoke("cancel", { id: key });

  const running = downloads.filter((d) => d.state === "running");
  const progressOf = (id: string) => {
    const d = running.find((x) => x.card.id === id);
    return d ? (d.progress?.percent ?? 0) : undefined;
  };

  async function restartToUpdate() {
    setRestarting(true);
    try {
      await update!.restart(); // installs the downloaded update, then restarts
    } catch (err) {
      setError(String(err));
      setRestarting(false);
    }
  }

  const open = (card: Card) => {
    setView({ name: "watch", card });
    if (card.title) setHistory((list) => [card, ...list.filter((c) => c.id !== card.id)].slice(0, 100));
  };

  return (
    <div className={guide ? "app" : "app mini"}>
      <header className="masthead">
        <div className="start">
          <button className="round" onClick={() => setGuide(!guide)} aria-label="Menu">
            <Icon d={I.menu} />
          </button>
          <button className="logo" onClick={() => setView({ name: "home" })} aria-label="Home">
            <span className="logo-mark" aria-hidden="true"><Icon d={I.download} size={18} /></span>
            <span className="logo-text">Video Downloader</span>
          </button>
        </div>
        <form className="search" onSubmit={(e) => search(query, e)} role="search">
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search or paste a link" aria-label="Search or paste a link" />
          <button type="submit" className="search-button" aria-label="Search">
            {searching ? <span className="spinner" /> : <Icon d={I.search} />}
          </button>
        </form>
        <div className="end">
          {update && updateReady && (
            <div className="menu-host">
              <button className="pill update-pill" onClick={() => setNotesOpen(!notesOpen)} aria-expanded={notesOpen}>
                Version {update.version} is ready
              </button>
              {notesOpen && (
                <div className="menu notes" role="dialog" aria-label={`What's new in ${update.version}`}>
                  <p className="menu-title">What's new in {update.version}</p>
                  <p className="notes-text">{update.notes || "Bug fixes and improvements."}</p>
                  <button className="pill primary-pill" onClick={restartToUpdate} disabled={restarting}>
                    {restarting ? "Restarting…" : "Restart to update"}
                  </button>
                </div>
              )}
            </div>
          )}
          <button className="round badge-host" onClick={() => setView({ name: "downloads" })} aria-label="Downloads">
            <Icon d={I.download} />
            {running.length > 0 && <span className="badge">{running.length}</span>}
          </button>
        </div>
      </header>

      <nav className="guide" aria-label="Sections">
        <button className={view.name === "home" || view.name === "watch" ? "entry active" : "entry"} onClick={() => setView({ name: "home" })}>
          <Icon d={I.home} /><span>Home</span>
        </button>
        <button className={view.name === "downloads" ? "entry active" : "entry"} onClick={() => setView({ name: "downloads" })}>
          <Icon d={I.download} /><span>Downloads</span>
        </button>
        <button className={view.name === "history" ? "entry active" : "entry"} onClick={() => setView({ name: "history" })}>
          <Icon d={I.history} /><span>History</span>
        </button>
        <div className="guide-extra">
          <hr />
          <label className="setting">
            <span>Signed-in browser</span>
            <select value={browser} onChange={(e) => setBrowser(e.target.value as Browser)}>
              <option value="">None</option>
              <option value="chrome">Chrome</option>
              <option value="firefox">Firefox</option>
              <option value="safari">Safari</option>
              <option value="edge">Edge</option>
              <option value="brave">Brave</option>
            </select>
            <small>Use it when a video asks you to sign in.</small>
          </label>
          {tools && !tools.ffmpeg && <p className="note">Install ffmpeg to download in HD.</p>}
          {tools && !tools.js && <p className="note">Install deno or node: YouTube needs one.</p>}
          <p className="note">Only download videos you have the right to.</p>
        </div>
      </nav>

      <main className="page">
        {error && <p className="error" role="alert">{error}</p>}
        {view.name === "home" && (
          <Home results={results} searched={searched} searching={searching} onSearch={(q) => { setQuery(q === "All" ? "" : q); search(q === "All" ? "Music" : q); }}
            onOpen={open} onDownload={(card) => download(card, "best")} progressOf={progressOf} />
        )}
        {view.name === "watch" && (
          <Watch key={view.card.url} card={view.card} browser={browser} downloads={downloads}
            upNext={results.filter((c) => c.id !== view.card.id)} onOpen={open}
            onDownload={download} onCancel={cancel} progressOf={progressOf} />
        )}
        {view.name === "history" && (
          <History history={history} onOpen={open} onDownload={(card) => download(card, "best")}
            progressOf={progressOf} onClear={() => setHistory([])} />
        )}
        {view.name === "downloads" && (
          <Downloads downloads={downloads} onCancel={cancel} onOpen={open}
            onClear={() => setDownloads((list) => list.filter((d) => d.state === "running"))} />
        )}
      </main>
    </div>
  );
}

// --- home ----------------------------------------------------------------------

function Home(props: {
  results: Card[];
  searched: string;
  searching: boolean;
  onSearch: (q: string) => void;
  onOpen: (card: Card) => void;
  onDownload: (card: Card) => void;
  progressOf: (id: string) => number | undefined;
}) {
  return (
    <>
      <div className="chips" role="toolbar" aria-label="Topics">
        {TOPICS.map((t) => (
          <button key={t} className={t === props.searched || (t === "All" && props.searched === "Music") ? "chip on" : "chip"}
            onClick={() => props.onSearch(t)}>{t}</button>
        ))}
      </div>
      <section className="grid" aria-busy={props.searching}>
        {props.results.map((card) => (
          <VideoTile key={card.id} card={card} progress={props.progressOf(card.id)}
            onOpen={() => props.onOpen(card)} onDownload={() => props.onDownload(card)} />
        ))}
        {props.searching && props.results.length === 0 &&
          Array.from({ length: 8 }, (_, i) => <div key={i} className="tile skeleton"><div className="thumb" /></div>)}
        {!props.searching && props.searched && props.results.length === 0 && (
          <p className="muted">No results for “{props.searched}”. Try other words.</p>
        )}
      </section>
    </>
  );
}

function Thumb({ src, duration, progress }: { src: string; duration: number | null; progress?: number }) {
  return (
    <div className="thumb">
      {src && <img src={src} alt="" loading="lazy" />}
      {duration != null && <span className="duration">{clock(duration)}</span>}
      {progress !== undefined && (
        <span className="track" role="progressbar" aria-valuenow={Math.round(progress)} aria-label="Download progress">
          <span style={{ width: `${Math.max(progress, 2)}%` }} />
        </span>
      )}
    </div>
  );
}

function Avatar({ name, small }: { name: string | null; small?: boolean }) {
  return (
    <span className={small ? "avatar small" : "avatar"} style={{ background: `hsl(${hue(name)} 45% 42%)` }} aria-hidden="true">
      {initial(name)}
    </span>
  );
}

function VideoTile(props: { card: Card; progress?: number; onOpen: () => void; onDownload: () => void }) {
  const { card } = props;
  return (
    <article className="tile">
      <button className="tile-open" onClick={props.onOpen} aria-label={`Watch ${card.title}`}>
        <Thumb src={card.thumbnail} duration={card.duration} progress={props.progress} />
      </button>
      <div className="details">
        <Avatar name={card.channel} />
        <div className="text">
          <button className="title" onClick={props.onOpen} title={card.title}>{card.title}</button>
          <p className="byline">{card.channel}</p>
          {card.views != null && <p className="byline">{views(card.views)}</p>}
        </div>
        <button className="round small" onClick={props.onDownload} disabled={props.progress !== undefined}
          aria-label={`Download ${card.title}`} title={props.progress !== undefined ? "Downloading" : "Download"}>
          <Icon d={I.download} />
        </button>
      </div>
    </article>
  );
}

// --- watch ---------------------------------------------------------------------

function Watch(props: {
  card: Card;
  browser: Browser;
  downloads: Download[];
  upNext: Card[];
  onOpen: (card: Card) => void;
  onDownload: (card: Card, quality: Quality) => void;
  onCancel: (key: string) => void;
  progressOf: (id: string) => number | undefined;
}) {
  const [video, setVideo] = useState<Video>();
  const [error, setError] = useState<string>();
  const [quality, setQuality] = useState<Quality>("best");
  const [menu, setMenu] = useState(false);
  const [playable, setPlayable] = useState(true);
  const [buffering, setBuffering] = useState(true);
  const [more, setMore] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    pyInvoke<Video>("video", { url: props.card.url, browser: props.browser || null })
      .then(setVideo, (err) => setError(String(err)));
  }, [props.card.url, props.browser]);

  useEffect(() => {
    if (!menu) return;
    const close = (e: MouseEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setMenu(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menu]);

  const card: Card = video
    ? { ...props.card, id: video.id, title: video.title, channel: video.channel,
        duration: video.duration, views: video.views, thumbnail: props.card.thumbnail || video.thumbnail || "" }
    : props.card;
  const current = props.downloads.find((d) => d.card.id === card.id && d.quality === quality);
  const title = video?.title || props.card.title;

  function pick(q: Quality) {
    setQuality(q);
    setMenu(false);
    props.onDownload(card, q);
  }

  return (
    <div className="watch">
      <div className="primary">
        <div className="player">
          {video?.stream && playable ? (
            <video src={video.stream} poster={card.thumbnail || undefined} controls autoPlay
              onError={() => setPlayable(false)}
              onWaiting={() => setBuffering(true)}
              onCanPlay={(e) => {
                setBuffering(false);
                const v = e.currentTarget;
                // WebKit blocks autoplay with sound once the click is past: start muted
                if (v.paused && !v.dataset.tried) {
                  v.dataset.tried = "1";
                  v.play().catch(() => { v.muted = true; return v.play(); }).catch(() => {});
                }
              }} />
          ) : (
            card.thumbnail && <img src={card.thumbnail} alt="" />
          )}
          {((!video && !error) || (video?.stream && playable && buffering)) && (
            <span className="spinner big" aria-label="Loading the video" />
          )}
          {video && !playable && <p className="player-note">This video can't be played here. Download it to watch it.</p>}
        </div>

        <h1 className="watch-title">{title || "Loading…"}</h1>
        <div className="owner-row">
          <div className="owner">
            <Avatar name={card.channel} />
            <div>
              <p className="channel">{card.channel ?? ""}</p>
              {video?.likes != null && <p className="byline">{compact.format(video.likes)} likes</p>}
            </div>
          </div>
          <div className="actions">
            {current?.state === "running" ? (
              <div className="pill progress-pill">
                <span className="mini-bar"><span style={{ width: `${current.progress?.percent ?? 0}%` }} /></span>
                <ProgressText progress={current.progress} />
                <button className="round small" onClick={() => props.onCancel(current.key)} aria-label="Cancel download">
                  <Icon d={I.close} size={20} />
                </button>
              </div>
            ) : (
              <div className="menu-host" ref={menuRef}>
                <button className="pill" onClick={() => setMenu(!menu)} disabled={!card.url} aria-expanded={menu}>
                  <Icon d={current?.state === "done" ? I.check : I.download} />
                  {current?.state === "done" ? "Downloaded" : "Download"}
                </button>
                {menu && (
                  <div className="menu" role="menu">
                    <p className="menu-title">Download quality</p>
                    {(video?.qualities ?? ["best", "audio"]).map((q) => (
                      <button key={q} role="menuitem" className="menu-item" onClick={() => pick(q)}>
                        {qualityLabel(q)}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
            {current?.state === "done" && current.file && (
              <button className="pill" onClick={() => pyInvoke("reveal", { path: current.file })}>
                <Icon d={I.folder} /> Show in folder
              </button>
            )}
          </div>
        </div>
        {current?.state === "failed" && <p className="error">{current.error}</p>}
        {error && <p className="error" role="alert">{error}</p>}

        {video && (
          <div className={more ? "description open" : "description"} onClick={() => !more && setMore(true)}>
            <p className="stats">
              {video.views != null && <span>{views(video.views)}</span>}
              {video.uploaded && <span>{ago(video.uploaded)}</span>}
            </p>
            <p className="desc-text">{video.description || "No description."}</p>
            <button className="link" onClick={(e) => { e.stopPropagation(); setMore(!more); }}>
              {more ? "Show less" : "...more"}
            </button>
          </div>
        )}
      </div>

      <aside className="secondary" aria-label="Up next">
        {props.upNext.slice(0, 15).map((c) => (
          <button key={c.id} className="compact" onClick={() => props.onOpen(c)}>
            <Thumb src={c.thumbnail} duration={c.duration} progress={props.progressOf(c.id)} />
            <div className="text">
              <span className="title">{c.title}</span>
              <span className="byline">{c.channel}</span>
              {c.views != null && <span className="byline">{views(c.views)}</span>}
            </div>
          </button>
        ))}
      </aside>
    </div>
  );
}

function ProgressText({ progress }: { progress?: Progress }) {
  return (
    <span className="progress-text">
      {!progress && "Starting…"}
      {progress?.status === "downloading" &&
        `${progress.percent.toFixed(0)}%` + (progress.speed ? ` · ${speed(progress.speed)}` : "") +
          (progress.eta != null ? ` · ${clock(progress.eta)} left` : "")}
      {progress?.status === "processing" && "Merging video and sound…"}
      {progress?.status === "finished" && "Done"}
    </span>
  );
}

// --- history ----------------------------------------------------------------------

function History(props: {
  history: Card[];
  onOpen: (card: Card) => void;
  onDownload: (card: Card) => void;
  progressOf: (id: string) => number | undefined;
  onClear: () => void;
}) {
  return (
    <section className="downloads">
      <div className="downloads-head">
        <h1>History</h1>
        {props.history.length > 0 && <button className="pill" onClick={props.onClear}>Clear history</button>}
      </div>
      {props.history.length === 0 ? (
        <div className="empty">
          <span className="empty-icon"><Icon d={I.history} size={56} /></span>
          <p className="empty-title">Videos you watch appear here</p>
          <p className="byline">They stay here after you close the app.</p>
        </div>
      ) : (
        <section className="grid">
          {props.history.map((card) => (
            <VideoTile key={card.id} card={card} progress={props.progressOf(card.id)}
              onOpen={() => props.onOpen(card)} onDownload={() => props.onDownload(card)} />
          ))}
        </section>
      )}
    </section>
  );
}

// --- downloads -------------------------------------------------------------------

function Downloads(props: {
  downloads: Download[];
  onCancel: (key: string) => void;
  onOpen: (card: Card) => void;
  onClear: () => void;
}) {
  return (
    <section className="downloads">
      <div className="downloads-head">
        <h1>Downloads</h1>
        {props.downloads.some((d) => d.state !== "running") && (
          <button className="pill" onClick={props.onClear}>Clear finished</button>
        )}
      </div>
      {props.downloads.length === 0 && (
        <div className="empty">
          <span className="empty-icon"><Icon d={I.download} size={56} /></span>
          <p className="empty-title">Videos you download appear here</p>
          <p className="byline">Press Download under a video to save it to your Downloads folder.</p>
        </div>
      )}
      <ul>
        {props.downloads.map((d) => (
          <li key={d.key} className="row">
            <button className="row-thumb" onClick={() => props.onOpen(d.card)} aria-label={`Watch ${d.card.title}`}>
              <Thumb src={d.card.thumbnail} duration={d.card.duration}
                progress={d.state === "running" ? (d.progress?.percent ?? 0) : undefined} />
            </button>
            <div className="row-body">
              <h3>{d.card.title}</h3>
              <p className="byline">{d.card.channel} · {qualityLabel(d.quality)}</p>
              {d.state === "running" && <p className="byline"><ProgressText progress={d.progress} /></p>}
              {d.state === "failed" && <p className="error">{d.error}</p>}
              {d.state === "cancelled" && <p className="byline">Cancelled</p>}
              {d.state === "done" && <p className="byline">Saved</p>}
            </div>
            <div className="row-actions">
              {d.state === "running" && (
                <button className="round" onClick={() => props.onCancel(d.key)} aria-label="Cancel download">
                  <Icon d={I.close} />
                </button>
              )}
              {d.state === "done" && d.file && (
                <button className="pill" onClick={() => pyInvoke("reveal", { path: d.file })}>
                  <Icon d={I.folder} /> Show in folder
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
