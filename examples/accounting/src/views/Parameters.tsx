import { useEffect, useState, type FormEvent } from "react";
import { api, type Settings } from "../api";
import { Button, Card, Field, Hint, Notice, notify } from "../ui";

const COUNTRIES: [string, string][] = [["FR", "France"], ["MG", "Madagascar"]];
const CURRENCIES: [string, string][] = [["EUR", "Euro (EUR)"], ["MGA", "Ariary (MGA)"], ["USD", "Dollar US (USD)"]];
const REGIMES: [string, string][] = [
  ["reel_normal", "Régime réel normal"], ["simplifie", "Régime simplifié"], ["franchise", "Franchise en base"],
];
const PERIODS: [string, string][] = [["monthly", "Mensuelle"], ["quarterly", "Trimestrielle"]];

const MODULES: { key: keyof Settings; label: string; help: string }[] = [
  {
    key: "multi_currency", label: "Multi-devise",
    help: "Factures, achats et écritures en devise (USD, MGA). Réévaluation à la clôture : pertes latentes au 476, gains au 477.",
  },
  {
    key: "budget", label: "Budget",
    help: "Budget mensuel par compte de produits et de charges, comparé au réel de l'exercice.",
  },
  {
    key: "analytics", label: "Comptabilité analytique",
    help: "Axes (projets, services…) et sections, pour répartir produits et charges.",
  },
];

/** Parameters of the company file. Saving can show or hide the screens of a module. */
export function Parameters() {
  const [form, setForm] = useState<Settings | null>(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.settings().then(setForm, (e: unknown) => setError(String(e)));
  }, []);

  if (!form) return error ? <Notice>{error}</Notice> : <p className="muted">Chargement…</p>;

  const set = (key: keyof Settings, value: string) => {
    setSaved(false);
    setForm({ ...form, [key]: value });
  };
  const toggle = (key: keyof Settings) => set(key, form[key] === "true" ? "false" : "true");

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const next = await api.settingsSave(form!);
      setForm(next);
      setSaved(true);
      notify("Paramètres enregistrés.");
      window.dispatchEvent(new Event("app:settings"));
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <form onSubmit={save} className="stack">
      <Hint>
        Ces réglages décident du pays (plan comptable, règles fiscales), de la devise de base et des modules actifs.
        Les modules désactivés disparaissent du menu. Les données existantes ne sont jamais effacées.
      </Hint>
      {error && <Notice>{error}</Notice>}
      <Card title="Pays et devise" icon="company">
        <div className="form grid-3">
          <Field label="Pays" help="Le pays choisit le plan comptable et les règles fiscales. Madagascar : profil en préparation, le plan PCG 2005 n'est pas encore intégré.">
            <select value={form.country} onChange={(e) => set("country", e.target.value)}>
              {COUNTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Devise de base" help="Devise de tenue des comptes. Les factures et achats en devise sont convertis dans cette devise au taux saisi.">
            <select value={form.currency} onChange={(e) => set("currency", e.target.value)}>
              {CURRENCIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Début de l'exercice" help="Mois et jour du premier jour de l'exercice, au format MM-JJ. 01-01 pour une année civile.">
            <input value={form.fiscal_year_start} placeholder="01-01" pattern="\d{2}-\d{2}" onChange={(e) => set("fiscal_year_start", e.target.value)} />
          </Field>
        </div>
      </Card>
      <Card title="TVA" icon="percent">
        <div className="form grid-3">
          <Field label="Régime de TVA" help="Régime réel normal : déclaration CA3 (mensuelle ou trimestrielle). Le régime simplifié et la franchise ont leurs propres déclarations, pas encore gérées.">
            <select value={form.vat_regime} onChange={(e) => set("vat_regime", e.target.value)}>
              {REGIMES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Périodicité" help="Fréquence de dépôt de la déclaration de TVA. Le régime réel normal est en principe mensuel au-delà d'un seuil de chiffre d'affaires.">
            <select value={form.vat_period} onChange={(e) => set("vat_period", e.target.value)}>
              {PERIODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
        </div>
      </Card>
      <Card title="Modules" icon="sliders">
        <ul className="modules">
          {MODULES.map((m) => (
            <li key={m.key}>
              <label className="check">
                <input type="checkbox" checked={form[m.key] === "true"} onChange={() => toggle(m.key)} />
                <span>{m.label}</span>
              </label>
              <p className="muted">{m.help}</p>
            </li>
          ))}
          <li>
            <label className="check">
              <input type="checkbox" disabled />
              <span>Multi-sociétés</span>
            </label>
            <p className="muted">Plusieurs dossiers dans la même installation. À venir.</p>
          </li>
        </ul>
      </Card>
      <div className="form-actions">
        {saved && <span className="muted">Enregistré.</span>}
        <Button variant="primary" type="submit">Enregistrer</Button>
      </div>
    </form>
  );
}
