import { useEffect, useRef, useState } from "react";
import { focusRow } from "./focus";
import { Search } from "./Search";
import appIcon from "./assets/app-icon.png";
import { api, currentYear, setBookCurrency, type ExportKind, type AuthState, type Settings as SettingsValues, type User } from "./api";
import { Icon, type IconName } from "./Icon";
import { Bank } from "./views/Bank";
import { Accounts } from "./views/Accounts";
import { Assets } from "./views/Assets";
import { Lettering } from "./views/Lettering";
import { Avoirs } from "./views/Avoirs";
import { Achats } from "./views/Achats";
import { Reglements } from "./views/Reglements";
import { Produits } from "./views/Produits";
import { Releves } from "./views/Releves";
import { Tresorerie } from "./views/Tresorerie";
import { Justificatifs } from "./views/Justificatifs";
import { Paie } from "./views/Paie";
import { Quotes } from "./views/Quotes";
import { Contacts } from "./views/Contacts";
import { Dashboard } from "./views/Dashboard";
import { Invoices } from "./views/Invoices";
import { Journal } from "./views/Journal";
import { Reports } from "./views/Reports";
import { Settings } from "./views/Settings";
import { Budget } from "./views/Budget";
import { Analytique } from "./views/Analytique";
import { Devises } from "./views/Devises";
import { Ca3 } from "./views/Ca3";
import { Login } from "./views/Login";
import { getTheme, setTheme, type Theme } from "./theme";
import { readDataUrl } from "./files";
import { Notice, notify, Toaster } from "./ui";

type ViewProps = { year: string; isAdmin: boolean; canWrite: boolean };
type View = React.ComponentType<ViewProps>;
/** `module`: the screen is shown only when this parameter is on (see views/Parameters.tsx). */
/** The screens with a CSV export of their whole list. */
const EXPORTS: Record<string, ExportKind> = {
  invoices: "invoices", purchases: "purchases", contacts: "contacts", accounts: "accounts", journal: "entries",
};

type Section = { id: string; label: string; icon: IconName; view: View; create?: string; module?: "budget" | "analytics" | "multi_currency" };

const GROUPS: { title: string; items: Section[] }[] = [
  {
    title: "Activité",
    items: [
      { id: "dashboard", label: "Tableau de bord", icon: "dashboard", view: Dashboard },
      { id: "invoices", label: "Factures", icon: "invoice", view: Invoices, create: "Nouvelle facture" },
      { id: "credits", label: "Avoirs", icon: "refund", view: Avoirs },
      { id: "quotes", label: "Devis", icon: "invoice", view: Quotes, create: "Nouveau devis" },
      { id: "statements", label: "Relevés", icon: "statement", view: Releves },
      { id: "products", label: "Articles", icon: "catalog", view: Produits, create: "Nouvel article" },
      { id: "journal", label: "Journal", icon: "journal", view: Journal, create: "Nouvelle écriture" },
      { id: "contacts", label: "Tiers", icon: "contacts", view: Contacts, create: "Nouveau tiers" },
    ],
  },
  {
    title: "Achats et trésorerie",
    items: [
      { id: "purchases", label: "Achats", icon: "purchases", view: Achats, create: "Nouvel achat" },
      { id: "payments", label: "Règlements", icon: "cash", view: Reglements },
      { id: "treasury", label: "Trésorerie", icon: "money", view: Tresorerie },
      { id: "payroll", label: "Paie", icon: "user", view: Paie, create: "Nouveau bulletin" },
    ],
  },
  {
    title: "Comptabilité",
    items: [
      { id: "accounts", label: "Plan comptable", icon: "list", view: Accounts, create: "Nouveau compte" },
      { id: "lettering", label: "Lettrage", icon: "link", view: Lettering },
      { id: "documents", label: "Justificatifs", icon: "upload", view: Justificatifs },
      { id: "assets", label: "Immobilisations", icon: "book", view: Assets, create: "Nouvelle immobilisation" },
      { id: "bank", label: "Banque", icon: "bank", view: Bank },
      { id: "reports", label: "Rapports & TVA", icon: "reports", view: Reports },
      { id: "ca3", label: "Déclaration TVA (CA3)", icon: "percent", view: Ca3 },
    ],
  },
  {
    title: "Pilotage",
    items: [
      { id: "budget", label: "Budget", icon: "calendar", view: Budget, module: "budget" },
      { id: "analytics", label: "Analytique", icon: "list", view: Analytique, module: "analytics" },
      { id: "fx", label: "Devises", icon: "percent", view: Devises, module: "multi_currency" },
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
  return <Workspace user={user} onPhoto={(photo) => setUser({ ...user, photo })}
    onSignOut={async () => { await api.logout(); setUser(null); setAuth({ has_users: true, user: null }); }} />;
}

function Workspace({ user, onSignOut, onPhoto }: { user: User; onSignOut: () => void; onPhoto: (photo: string) => void }) {
  const isAdmin = user.role === "admin";
  const canWrite = user.role !== "reader";
  const [section, setSection] = useState("dashboard");
  const [modules, setModules] = useState<SettingsValues | null>(null);
  useEffect(() => {
    const load = () => api.settings().then((v) => {
      setModules(v);
      setBookCurrency(v.currency || "EUR"); // amounts and labels follow the company's book currency
    }, () => setModules({}));
    load();
    // the parameters screen announces a save: the menu follows the new modules
    window.addEventListener("app:settings", load);
    return () => window.removeEventListener("app:settings", load);
  }, []);
  // a module screen is listed only when its parameter is on; the backend refuses it too
  const visibleGroups = GROUPS.map((g) => ({
    ...g,
    items: g.items.filter((i) => !i.module || modules?.[i.module] === "true"),
  })).filter((g) => g.items.length > 0);
  const [theme, setThemeState] = useState<Theme>(getTheme());
  const toggleTheme = () => {
    const next: Theme = theme === "light" ? "dark" : "light";
    setTheme(next);
    setThemeState(next);
  };
  const thisYear = Number(currentYear());
  const [year, setYear] = useState(String(thisYear));
  const years = [thisYear, thisYear - 1, thisYear - 2].map(String);
  const [found, setFound] = useState(0); // a search result remounts the view, even the one already shown
  const current = SECTIONS.find((s) => s.id === section)!;
  // the badge on "Factures": overdue invoices, counted again at each screen change
  const [overdue, setOverdue] = useState(0);
  useEffect(() => {
    api.dashboard(currentYear()).then((d) => setOverdue(d.overdue_invoices), () => setOverdue(0));
  }, [section]);
  const exportScreen = async () => {
    try {
      const path = await api.exportCsv(EXPORTS[section], year);
      notify(`Exporté : ${path}`);
    } catch (e) {
      notify(String(e), "error");
    }
  };
  const View = current.view;

  // the toolbar's primary action and Cmd/Ctrl+N both send "app:new" to the current view
  const create = () => window.dispatchEvent(new Event("app:new"));
  // Cmd/Ctrl+S sends the open form (the dialog's first, else the page's): the keyboard alternative to its button
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") {
        const form = document.querySelector<HTMLFormElement>(".scrim form") ?? document.querySelector<HTMLFormElement>("main form");
        if (form) {
          e.preventDefault();
          form.requestSubmit();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  // the guide on the dashboard asks for a screen by id
  useEffect(() => {
    const go = (e: Event) => setSection((e as CustomEvent<string>).detail);
    window.addEventListener("app:goto", go);
    return () => window.removeEventListener("app:goto", go);
  }, []);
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
      <Toaster />
      <nav className="sidebar" aria-label="Sections">
        <div className="brand" data-tauri-drag-region>
          <img src={appIcon} alt="" width={28} height={28} data-tauri-drag-region />
          <strong data-tauri-drag-region>Comptabilité</strong>
        </div>
        <div className="sidebar-scroll">
          {visibleGroups.map((g) => (
            <div className="nav-group" key={g.title}>
              <h3>{g.title}</h3>
              {g.items.map((s) => (
                <button key={s.id} className={`nav-item ${section === s.id ? "on" : ""}`} title={s.label}
                  aria-current={section === s.id ? "page" : undefined} onClick={() => setSection(s.id)}>
                  <Icon name={s.icon} />
                  <span>{s.label}</span>
                  {s.id === "invoices" && overdue > 0 && (
                    <em className="badge" title={`${overdue} facture(s) en retard`}>{overdue}</em>
                  )}
                </button>
              ))}
            </div>
          ))}
        </div>
        <AccountMenu user={user} theme={theme} onTheme={toggleTheme} onSettings={() => setSection("settings")} onSignOut={onSignOut} onPhoto={onPhoto} />
      </nav>
      <header className="appbar" data-tauri-drag-region>
        <h1 className="appbar-title" data-tauri-drag-region>{current.label}</h1>
        <div className="page-actions">
          <Search onPick={(hit) => {
            if (years.includes(hit.date.slice(0, 4))) setYear(hit.date.slice(0, 4));
            setSection(hit.screen);
            focusRow(hit.position, hit.title, hit.date);
            setFound((n) => n + 1);
          }} />
          <label className="year">
            <Icon name="calendar" size={15} />
            <select value={year} onChange={(e) => setYear(e.target.value)} aria-label="Exercice">
              {years.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          </label>
          {EXPORTS[section] && (
            <button type="button" className="btn" onClick={exportScreen} title="Exporter en CSV">
              <Icon name="download" size={15} />
              <span>Exporter</span>
            </button>
          )}
          {current.create && canWrite && (
            <button type="button" className="btn btn-primary" onClick={create} title={current.create}>
              <Icon name="plus" size={15} />
              <span>{current.create}</span>
            </button>
          )}
        </div>
      </header>
      <main className="content">
        <View key={found} year={year} isAdmin={isAdmin} canWrite={canWrite} />
      </main>
    </div>
  );
}

/** The signed-in user: avatar at the foot of the sidebar, a popup with the account and its actions. */
function AccountMenu({ user, theme, onTheme, onSettings, onSignOut, onPhoto }: {
  user: User; theme: Theme; onTheme: () => void; onSettings: () => void; onSignOut: () => void; onPhoto: (photo: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const photoInput = useRef<HTMLInputElement>(null);
  async function changePhoto(file: File | undefined) {
    if (!file) return;
    setPhotoError(null);
    try {
      const url = await readDataUrl(file);
      await api.profilePhotoSave(url);
      onPhoto(url);
    } catch (e) {
      setPhotoError(String(e));
    }
  }
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDown);
    window.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); window.removeEventListener("keydown", onKey); };
  }, [open]);
  const name = user.full_name || user.username;
  const pick = (fn: () => void) => () => { setOpen(false); fn(); };
  return (
    <div className="account-menu" ref={ref}>
      <button type="button" className="avatar-button" onClick={() => setOpen(!open)} aria-haspopup="menu"
        aria-expanded={open} aria-label={`Compte : ${name}`}>
        {user.photo ? <img className="avatar" src={user.photo} alt="" /> : <span className="avatar">{name.slice(0, 1).toUpperCase()}</span>}
        <span className="account-name"><strong>{name}</strong><small>{user.role_label}</small></span>
      </button>
      <input ref={photoInput} type="file" accept="image/png,image/jpeg" hidden onChange={(e) => changePhoto(e.target.files?.[0])} />
      {open && (
        <div className="popup" role="menu">
          <div className="popup-head">
            <span className="avatar big">{name.slice(0, 1).toUpperCase()}</span>
            <div><strong>{name}</strong><span>{user.username} · {user.role_label}</span></div>
          </div>
          {photoError && <Notice>{photoError}</Notice>}
          <button role="menuitem" className="popup-item" onClick={() => photoInput.current?.click()}><Icon name="user" size={16} />Changer la photo…</button>
          <button role="menuitem" className="popup-item" onClick={pick(onSettings)}><Icon name="sliders" size={16} />Paramètres</button>
          <button role="menuitem" className="popup-item" onClick={pick(onTheme)}>
            <Icon name={theme === "light" ? "moon" : "sun"} size={16} />{theme === "light" ? "Mode sombre" : "Mode clair"}
          </button>
          <div className="popup-sep" />
          <button role="menuitem" className="popup-item danger" onClick={pick(onSignOut)}><Icon name="logout" size={16} />Se déconnecter</button>
        </div>
      )}
    </div>
  );
}
