import { useEffect, useState, type FormEvent } from "react";
import { listen } from "pytauri-next";
import { save } from "pytauri-next/dialog";
import {
  isPermissionGranted,
  requestPermission,
  sendNotification,
} from "pytauri-next/notification";
import { setBars } from "pytauri-next/screen";
// the typed client generated from the Python commands (`pytauri-next gen-ts`)
import * as api from "./client/apiClient";
import type { Note } from "./client/_apiTypes";
import "./App.css";

type Theme = "light" | "dark";
const SETTINGS = "settings.json"; // a Store file in the app data directory

async function notify(title: string, body: string) {
  let granted = await isPermissionGranted();
  if (!granted) granted = (await requestPermission()) === "granted";
  if (granted) sendNotification({ title, body });
}

export default function App() {
  const [notes, setNotes] = useState<Note[]>([]);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [theme, setTheme] = useState<Theme>("light");
  const [stats, setStats] = useState("");
  const [message, setMessage] = useState("");

  // Python -> frontend: the `stats` events of the background task
  useEffect(() => {
    const unlisten = listen<{ notes: number; time: string }>("stats", (e) =>
      setStats(`${e.payload.notes} notes · ${e.payload.time}`),
    );
    return () => void unlisten.then((stop) => stop());
  }, []);

  // load the notes (SQLite) and the theme (Store)
  useEffect(() => {
    api.listNotes().then(setNotes);
    api.storeGet({ path: SETTINGS, key: "theme" }).then((t) => {
      if (t === "light" || t === "dark") setTheme(t);
    });
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    void setBars(); // on a phone: the bars of the system take the color of the page
  }, [theme]);

  async function toggleTheme() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    await api.storeSet({ path: SETTINGS, key: "theme", value: next });
  }

  async function add(e: FormEvent) {
    e.preventDefault();
    try {
      const note = await api.addNote({ title, body });
      setNotes([note, ...notes]);
      setTitle("");
      setBody("");
      setMessage("");
    } catch (err) {
      setMessage(String(err)); // e.g. the validation error of an empty title
    }
  }

  async function remove(id: number) {
    await api.deleteNote(id);
    setNotes(notes.filter((n) => n.id !== id));
  }

  async function exportAll() {
    const path = await save({ defaultPath: "notes.md", filters: [{ name: "Markdown", extensions: ["md"] }] });
    if (!path) return;
    const count = await api.exportNotes({ path });
    setMessage(`Exported ${count} notes to ${path}`);
    await notify("Notes exported", `${count} notes in ${path}`);
  }

  return (
    <main className="showcase">
      <header>
        <h1>Notes</h1>
        <span className="stats">{stats}</span>
        <button onClick={toggleTheme} aria-label="Toggle theme">
          {theme === "light" ? "Dark" : "Light"} theme
        </button>
        <button onClick={exportAll}>Export…</button>
      </header>

      <form onSubmit={add}>
        <input value={title} onChange={(e) => setTitle(e.currentTarget.value)} placeholder="Title" />
        <textarea value={body} onChange={(e) => setBody(e.currentTarget.value)} placeholder="Note" rows={3} />
        <button type="submit">Add</button>
      </form>
      {message && <p className="message">{message}</p>}

      <ul>
        {notes.map((note) => (
          <li key={note.id}>
            <div>
              <strong>{note.title}</strong> <small>{note.created}</small>
              {note.body && <p>{note.body}</p>}
            </div>
            <button onClick={() => remove(note.id)} aria-label={`Delete ${note.title}`}>
              Delete
            </button>
          </li>
        ))}
      </ul>
    </main>
  );
}
