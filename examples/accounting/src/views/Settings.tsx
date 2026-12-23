import { useState } from "react";
import { api } from "../api";
import { Icon } from "../Icon";
import { getTheme, setTheme, type Theme } from "../theme";
import { Button, Card, Segmented } from "../ui";
import { CompanyForm } from "./Company";
import { Users } from "./Users";

type Tab = "company" | "appearance" | "data" | "users";

export function Settings({ year, isAdmin }: { year: string; isAdmin: boolean }) {
  const [tab, setTab] = useState<Tab>("company");
  return (
    <>
      <Segmented value={tab} onChange={setTab} options={[
        { id: "company", label: "Société", icon: "company" },
        { id: "appearance", label: "Apparence", icon: "sun" },
        { id: "data", label: "Données", icon: "download" },
        ...(isAdmin ? [{ id: "users" as const, label: "Utilisateurs", icon: "contacts" as const }] : []),
      ]} />
      {tab === "company" && <CompanyForm />}
      {tab === "appearance" && <Appearance />}
      {tab === "data" && <Data year={year} />}
      {tab === "users" && isAdmin && <Users />}
    </>
  );
}

function Appearance() {
  const [theme, setLocal] = useState<Theme>(getTheme());
  const choose = (t: Theme) => { setTheme(t); setLocal(t); };
  return (
    <Card title="Apparence" icon="sun">
      <p className="muted">Le mode clair est le réglage par défaut. Le choix est gardé sur ce poste.</p>
      <Segmented value={theme} onChange={choose} options={[
        { id: "light", label: "Clair", icon: "sun" },
        { id: "dark", label: "Sombre", icon: "moon" },
      ]} />
    </Card>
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
      </div>
    </Card>
  );
}
