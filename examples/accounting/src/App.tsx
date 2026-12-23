import { useEffect, useState } from "react";
import appIcon from "./assets/app-icon.png";
import { api, currentYear, type AuthState, type User } from "./api";
import { Icon, type IconName } from "./Icon";
import { Bank } from "./views/Bank";
import { Accounts } from "./views/Accounts";
import { Assets } from "./views/Assets";
import { Lettering } from "./views/Lettering";
import { Quotes } from "./views/Quotes";
import { Contacts } from "./views/Contacts";
import { Dashboard } from "./views/Dashboard";
import { Invoices } from "./views/Invoices";
import { Journal } from "./views/Journal";
import { Reports } from "./views/Reports";
import { Settings } from "./views/Settings";
import { Login } from "./views/Login";
import { getTheme, setTheme, type Theme } from "./theme";

type ViewProps = { year: string; isAdmin: boolean; canWrite: boolean };
type View = React.ComponentType<ViewProps>;
type Section = { id: string; label: string; icon: IconName; view: View; create?: string };

const GROUPS: { title: string; items: Section[] }[] = [
  {
    title: "Activité",
    items: [
      { id: "dashboard", label: "Tableau de bord", icon: "dashboard", view: Dashboard },
      { id: "invoices", label: "Factures", icon: "invoice", view: Invoices, create: "Nouvelle facture" },
      { id: "quotes", label: "Devis", icon: "invoice", view: Quotes, create: "Nouveau devis" },
      { id: "journal", label: "Journal", icon: "journal", view: Journal, create: "Nouvelle écriture" },
      { id: "contacts", label: "Tiers", icon: "contacts", view: Contacts, create: "Nouveau tiers" },
    ],
  },
  {
    title: "Comptabilité",
    items: [
      { id: "accounts", label: "Plan comptable", icon: "list", view: Accounts, create: "Nouveau compte" },
      { id: "lettering", label: "Lettrage", icon: "link", view: Lettering },
      { id: "assets", label: "Immobilisations", icon: "book", view: Assets, create: "Nouvelle immobilisation" },
      { id: "bank", label: "Banque", icon: "bank", view: Bank },
      { id: "reports", label: "Rapports & TVA", icon: "reports", view: Reports },
    ],
  },
  {
    title: "Configuration",
    items: [{ id: "settings", label: "Paramètres", icon: "sliders", view: Settings }],
  },
];
const SECTIONS = GROUPS.flatMap((g) => g.items);

export default function App() {
  // the sign-in gate: first run creates the administrator, then every start asks for a sign-in
  const [auth, setAuth] = useState<AuthState | null>(null);
  const [user, setUser] = useState<User | null>(null);
  useEffect(() => {
    api.authState().then((st) => { setAuth(st); setUser(st.user); });
  }, []);
  if (!auth) return null;
  if (!user) {
    return <Login setup={!auth.has_users} onSignedIn={(u) => { setUser(u); setAuth({ has_users: true, user: u }); }} />;
  }
  return <Workspace user={user} onSignOut={async () => { await api.logout(); setUser(null); setAuth({ has_users: true, user: null }); }} />;
}

function Workspace({ user, onSignOut }: { user: User; onSignOut: () => void }) {
  const isAdmin = user.role === "admin";
  const canWrite = user.role !== "reader";
  const [section, setSection] = useState("dashboard");
  const [theme, setThemeState] = useState<Theme>(getTheme());
  const toggleTheme = () => {
    const next: Theme = theme === "light" ? "dark" : "light";
    setTheme(next);
    setThemeState(next);
  };
  const thisYear = Number(currentYear());
  const [year, setYear] = useState(String(thisYear));
  const years = [thisYear, thisYear - 1, thisYear - 2].map(String);
  const current = SECTIONS.find((s) => s.id === section)!;
  const View = current.view;

  // the toolbar's primary action and Cmd/Ctrl+N both send "app:new" to the current view
  const create = () => window.dispatchEvent(new Event("app:new"));
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "n" && current.create) {
        e.preventDefault();
        create();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [current.create]);

  return (
    <div className="window">
      {/* macOS overlay title bar: the web view covers it, so this strip keeps dragging and
          the double-click zoom (maximize) working, like a native title bar */}
      <div className="titlebar" data-tauri-drag-region />
      <nav className="sidebar" aria-label="Sections">
        <div className="brand">
          <img src={appIcon} alt="" width={28} height={28} />
          <div>
            <strong>Comptabilité</strong>
            <span>Exercice {year}</span>
          </div>
        </div>
        {GROUPS.map((g) => (
          <div className="nav-group" key={g.title}>
            <h3>{g.title}</h3>
            {g.items.map((s) => (
              <button key={s.id} className={`nav-item ${section === s.id ? "on" : ""}`}
                aria-current={section === s.id ? "page" : undefined} onClick={() => setSection(s.id)}>
                <Icon name={s.icon} />
                <span>{s.label}</span>
              </button>
            ))}
          </div>
        ))}
        <div className="account">
          <span className="avatar">{(user.full_name || user.username).slice(0, 1).toUpperCase()}</span>
          <div><strong>{user.full_name || user.username}</strong><span>{user.role_label}</span></div>
          <button className="btn btn-icon btn-subtle" onClick={onSignOut} aria-label="Se déconnecter" title="Se déconnecter">
            <Icon name="logout" size={16} />
          </button>
        </div>
        <button className="nav-item theme-toggle" onClick={toggleTheme}
          aria-label={theme === "light" ? "Passer en mode sombre" : "Passer en mode clair"}>
          <Icon name={theme === "light" ? "moon" : "sun"} />
          <span>{theme === "light" ? "Mode sombre" : "Mode clair"}</span>
        </button>
      </nav>
      <main className="content">
        <header className="toolbar">
          <h1>{current.label}</h1>
          <div className="toolbar-actions">
            <label className="year">
              <Icon name="calendar" size={16} />
              <select value={year} onChange={(e) => setYear(e.target.value)} aria-label="Exercice">
                {years.map((y) => <option key={y} value={y}>{y}</option>)}
              </select>
            </label>
            {current.create && canWrite && (
              <button type="button" className="btn btn-primary" onClick={create}>
                <Icon name="plus" size={16} />
                {current.create}
              </button>
            )}
          </div>
        </header>
        <View year={year} isAdmin={isAdmin} canWrite={canWrite} />
      </main>
    </div>
  );
}
