import { useEffect, useState } from "react";
import { currentYear } from "./api";
import { Contacts } from "./views/Contacts";
import { Dashboard } from "./views/Dashboard";
import { Invoices } from "./views/Invoices";
import { Journal } from "./views/Journal";
import { Reports } from "./views/Reports";

const SECTIONS = [
  { id: "dashboard", label: "Tableau de bord", view: Dashboard },
  { id: "invoices", label: "Factures", view: Invoices },
  { id: "journal", label: "Journal", view: Journal },
  { id: "contacts", label: "Tiers", view: Contacts },
  { id: "reports", label: "Rapports", view: Reports },
] as const;
type Id = (typeof SECTIONS)[number]["id"];

export default function App() {
  const [section, setSection] = useState<Id>("dashboard");
  const thisYear = Number(currentYear());
  const [year, setYear] = useState(String(thisYear));
  const years = [thisYear, thisYear - 1, thisYear - 2].map(String);
  const current = SECTIONS.find((s) => s.id === section)!;
  const View = current.view as React.ComponentType<{ year: string }>;

  // Cmd/Ctrl+N: "new" in the current section (each view listens for `app:new`)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "n") {
        e.preventDefault();
        window.dispatchEvent(new Event("app:new"));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="window">
      <nav className="sidebar" aria-label="Sections">
        <div className="brand">Comptabilité</div>
        {SECTIONS.map((s) => (
          <button key={s.id} className={`nav-item ${section === s.id ? "on" : ""}`}
            aria-current={section === s.id ? "page" : undefined} onClick={() => setSection(s.id)}>
            {s.label}
          </button>
        ))}
      </nav>
      <main className="content">
        <header className="toolbar">
          <h1>{current.label}</h1>
          <label className="year">
            Exercice
            <select value={year} onChange={(e) => setYear(e.target.value)}>
              {years.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          </label>
        </header>
        <View year={year} />
      </main>
    </div>
  );
}
