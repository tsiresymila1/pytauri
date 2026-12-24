import { useState, type FormEvent } from "react";
import { api, bookCurrency, symbolOf, today } from "../api";
import { Button, Card, Empty, Field, Hint, Notice, useLoad, notify } from "../ui";

const NAMES: Record<string, string> = { EUR: "Euro (EUR)", MGA: "Ariary (MGA)", USD: "Dollar US (USD)" };
/** The managed currencies other than the book currency: the ones that can have a rate. */
const foreignCurrencies = (): [string, string][] =>
  ["EUR", "MGA", "USD"].filter((c) => c !== bookCurrency()).map((c) => [c, NAMES[c]]);

/** Exchange rates (foreign units per 1 euro, the base) and the year-end revaluation. */
export function Devises({ canWrite }: { year: string; canWrite: boolean }) {
  const rates = useLoad(() => api.rates(), []);
  const [rate, setRate] = useState({ currency: foreignCurrencies()[0][0], day: today(), rate: "" });
  const [reval, setReval] = useState({ currency: foreignCurrencies()[0][0], day: today() });
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function saveRate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    const value = Number(rate.rate.replace(",", "."));
    if (!Number.isFinite(value) || value <= 0) {
      setError("Le taux doit être un nombre positif, par exemple 1,08 pour le dollar.");
      return;
    }
    try {
      await api.rateSet(rate.currency, rate.day, value);
      setMessage(`Taux ${rate.currency} enregistré au ${rate.day}.`);
      notify(`Taux ${rate.currency} enregistré.`);
      setRate({ ...rate, rate: "" });
      rates.reload();
    } catch (err) {
      setError(String(err));
    }
  }

  async function revalue(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const id = await api.revalue(reval.currency, reval.day);
      setMessage(id ? `Écriture de réévaluation n° ${id} créée.` : "Rien à réévaluer : les comptes sont déjà au taux du jour.");
      notify(id ? "Réévaluation enregistrée." : "Rien à réévaluer.");
    } catch (err) {
      setError(String(err));
    }
  }

  async function reverseYear() {
    setError(null);
    setMessage(null);
    const year = String(Number(reval.day.slice(0, 4)) + 1);
    try {
      const n = await api.reverseRevaluations(year);
      setMessage(n ? `${n} écriture(s) de reprise au 1er janvier ${year}.` : "Rien à reprendre pour l’année précédente.");
      notify(n ? `Reprise au 1er janvier ${year} enregistrée.` : "Rien à reprendre.");
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <>
      <Hint>
        Un taux indique combien vaut 1 unité de devise étrangère, dans la devise de la société, à une date donnée. Il sert à convertir les
        factures, achats et règlements en devise, puis à réévaluer les comptes en devise à la clôture.
        La réévaluation ne se fait qu'à votre demande ; elle crée une écriture avec le 476 (perte latente) ou le 477 (gain latent).
      </Hint>
      {error && <Notice>{error}</Notice>}
      {message && <p className="muted" role="status">{message}</p>}
      <div className="grid-2">
        <Card title="Taux de change" icon="percent">
          {rates.data && rates.data.length === 0 && <Empty icon="percent">Aucun taux saisi.</Empty>}
          {rates.data && rates.data.length > 0 && (
            <table className="table">
              <thead><tr><th scope="col">Date</th><th scope="col">Devise</th><th scope="col" className="num">{`Valeur de 1 unité (${symbolOf(bookCurrency())})`}</th></tr></thead>
              <tbody>
                {rates.data.map((r) => (
                  <tr key={`${r.currency}-${r.day}`}>
                    <td>{r.day}</td>
                    <td><span className="code">{r.currency}</span></td>
                    <td className="num">{r.rate.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 6 })}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {canWrite && (
            <form onSubmit={saveRate} className="form grid-2">
              <Field label="Devise" help="La devise étrangère. L'euro est la devise de base, il n'a pas de taux.">
                <select value={rate.currency} onChange={(e) => setRate({ ...rate, currency: e.target.value })}>
                  {foreignCurrencies().map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </Field>
              <Field label="Date du taux" help="Le taux vaut à partir de cette date, jusqu'au suivant.">
                <input type="date" required value={rate.day} onChange={(e) => setRate({ ...rate, day: e.target.value })} />
              </Field>
              <Field label={`Valeur de 1 unité (${symbolOf(bookCurrency())})`} help={`Combien vaut 1 unité de la devise en ${symbolOf(bookCurrency())} à cette date. Exemple : 1 USD = 0,92 € (EUR de base), ou 1 USD = 4 500 Ar (MGA de base).`}>
                <input required inputMode="decimal" value={rate.rate} onChange={(e) => setRate({ ...rate, rate: e.target.value })} />
              </Field>
              <div className="form-actions"><Button type="submit">Enregistrer le taux</Button></div>
            </form>
          )}
        </Card>
        <Card title="Réévaluation de clôture" icon="refund">
          <p className="muted">
            Compare chaque compte en devise à sa valeur au taux de la date, et poste la différence.
            Lancez-la à la clôture, après avoir saisi le taux de clôture.
          </p>
          {canWrite && (
            <form onSubmit={revalue} className="form grid-2">
              <Field label="Devise" help="Les comptes tenus dans cette devise seront réévalués.">
                <select value={reval.currency} onChange={(e) => setReval({ ...reval, currency: e.target.value })}>
                  {foreignCurrencies().map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </Field>
              <Field label="Date de clôture" help="Le taux utilisé est le dernier taux saisi à cette date ou avant.">
                <input type="date" required value={reval.day} onChange={(e) => setReval({ ...reval, day: e.target.value })} />
              </Field>
              <div className="form-actions"><Button type="submit" variant="primary">Réévaluer</Button></div>
            </form>
          )}
          {canWrite && (
            <div className="form-actions">
              <Button onClick={reverseYear}>Reprendre les réévaluations de l'année précédente</Button>
            </div>
          )}
          <p className="muted">
            À faire au 1er janvier : la reprise annule les écarts latents de l'an passé, avant la nouvelle réévaluation.
            Les règlements déjà saisis gardent leurs écarts réalisés (666 et 766).
          </p>
        </Card>
      </div>
    </>
  );
}
