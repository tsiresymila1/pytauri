import { useState } from "react";
import { api } from "../api";
import { Icon } from "../Icon";
import { getTheme, setTheme, type Theme } from "../theme";
import { getPageSize, PAGE_SIZES, setPageSize } from "../prefs";
import { readDataUrl } from "../files";
import { Button, Card, Field, Notice, Segmented, useLoad } from "../ui";
import { getPrinter, setPrinter } from "../printer";
import { CompanyForm } from "./Company";
import { Parameters } from "./Parameters";
import { Users } from "./Users";

type Tab = "company" | "parameters" | "appearance" | "printing" | "data" | "users";

export function Settings({ year, isAdmin }: { year: string; isAdmin: boolean }) {
  const [tab, setTab] = useState<Tab>("company");
  return (
    <>
      <Segmented value={tab} onChange={setTab} options={[
        { id: "company", label: "Société", icon: "company" },
        { id: "parameters", label: "Pays et modules", icon: "sliders" },
        { id: "appearance", label: "Apparence", icon: "sun" },
        { id: "printing", label: "Impression", icon: "pdf" },
        { id: "data", label: "Données", icon: "download" },
        ...(isAdmin ? [{ id: "users" as const, label: "Utilisateurs", icon: "contacts" as const }] : []),
      ]} />
      {tab === "company" && <CompanyForm />}
      {tab === "parameters" && <Parameters />}
      {tab === "appearance" && <Appearance />}
      {tab === "printing" && <Printing />}
      {tab === "data" && <Data year={year} />}
      {tab === "users" && isAdmin && <Users />}
    </>
  );
}

/** The printer for A4 documents (factures, avoirs, bulletins): sent without a print window. */
function Printing() {
  const list = useLoad(() => api.printers(), []);
  const [choice, setChoice] = useState(getPrinter() ?? "");
  return (
    <Card title="Impression" icon="pdf">
      <p className="muted">Les documents A4 partent directement sur l'imprimante choisie, sans fenêtre d'impression.</p>
      {list.error && <Notice>{list.error}</Notice>}
      <Field label="Imprimante" wide>
        <select value={choice} onChange={(e) => { setChoice(e.target.value); setPrinter(e.target.value || null); }}>
          <option value="">Imprimante par défaut{list.data?.default ? ` (${list.data.default})` : ""}</option>
          {(list.data?.printers ?? []).map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
      </Field>
    </Card>
  );
}

function Appearance() {
  const [theme, setLocal] = useState<Theme>(getTheme());
  const [size, setSize] = useState(getPageSize());
  const choose = (t: Theme) => { setTheme(t); setLocal(t); };
  const chooseSize = (n: number) => { setPageSize(n); setSize(n); };
  return (
    <>
      <Card title="Apparence" icon="sun">
        <p className="muted">Le mode clair est le réglage par défaut. Le choix est gardé sur ce poste.</p>
        <Segmented value={theme} onChange={choose} options={[
          { id: "light", label: "Clair", icon: "sun" },
          { id: "dark", label: "Sombre", icon: "moon" },
        ]} />
      </Card>
      <Card title="Listes" icon="list">
        <p className="muted">Nombre de lignes par page dans les factures, les écritures, les achats et le plan comptable.</p>
        <Field label="Lignes par page">
          <select value={size} onChange={(e) => chooseSize(Number(e.target.value))}>
            {PAGE_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </Field>
      </Card>
    </>
  );
}

function Data({ year }: { year: string }) {
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const run = (label: string, fn: () => Promise<string>) => async () => {
    setError(null);
    try {
      setSaved(`${label} : ${await fn()}`);
    } catch (e) {
      setError(String(e));
    }
  };
  const openDocs = async () => {
    await api.reveal(await api.documentsDir());
    return "ouvert";
  };
  return (
    <Card title="Données" icon="download">
      {error && <p className="bad">{error}</p>}
      {saved && <p className="good">{saved}</p>}
      <div className="action-list">
        <div><strong>Journal</strong><span className="muted">Toutes les écritures de l'exercice {year}, en CSV (séparateur ;).</span></div>
        <Button onClick={run("Journal", () => api.exportCsv("entries", year))}><Icon name="download" size={16} />Exporter</Button>
        <div><strong>FEC</strong><span className="muted">Fichier des écritures comptables de l'exercice, obligatoire en cas de contrôle fiscal.</span></div>
        <Button onClick={run("FEC", () => api.exportFec(year))}><Icon name="download" size={16} />Exporter</Button>
        <div><strong>Balance</strong><span className="muted">Débit et crédit de chaque compte, en CSV.</span></div>
        <Button onClick={run("Balance", () => api.exportCsv("trial-balance", year))}><Icon name="download" size={16} />Exporter</Button>
        <div><strong>Dossier des documents</strong><span className="muted">Factures PDF et exports, dans Documents/Accounting.</span></div>
        <Button onClick={run("Dossier", openDocs)}><Icon name="book" size={16} />Ouvrir</Button>
        <div><strong>Sauvegarde</strong><span className="muted">Une archive de toutes les données et des justificatifs (dans Documents/Accounting/sauvegardes).</span></div>
        <Button variant="primary" onClick={run("Sauvegarde", async () => { const p = await api.backupCreate(); await api.reveal(p); return p; })}>
          <Icon name="download" size={16} />Sauvegarder
        </Button>
        <div><strong>Restauration</strong><span className="muted">Remplace les données par une sauvegarde. Effet au prochain démarrage de l'app ; l'ancienne base est gardée à côté.</span></div>
        <label className="btn">
          Choisir une sauvegarde…
          <input type="file" accept=".zip" hidden onChange={async (e) => {
            const f = e.target.files?.[0];
            if (!f) return;
            setError(null);
            try {
              const url = await readDataUrl(f);
              await api.backupRestore(url.slice(url.indexOf(",") + 1));
              setSaved("Restauration enregistrée : fermez puis relancez l'app pour l'appliquer.");
            } catch (err) { setError(String(err)); }
          }} />
        </label>
      </div>
    </Card>
  );
}
