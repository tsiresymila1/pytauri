import { useState, type FormEvent } from "react";
import { api, today } from "../api";
import { Button, Card, Empty, Field, Hint, Notice, useLoad } from "../ui";

const FOREIGN: [string, string][] = [["USD", "Dollar US (USD)"], ["MGA", "Ariary (MGA)"]];

/** Exchange rates (foreign units per 1 euro, the base) and the year-end revaluation. */
export function Devises({ canWrite }: { year: string; canWrite: boolean }) {
  const rates = useLoad(() => api.rates(), []);
  const [rate, setRate] = useState({ currency: "USD", day: today(), rate: "" });
  const [reval, setReval] = useState({ currency: "USD", day: today() });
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
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <>
      <Hint>
        Un taux indique combien d'unités de devise valent 1 euro, à une date donnée. Il sert à convertir les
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
              <thead><tr><th scope="col">Date</th><th scope="col">Devise</th><th scope="col" className="num">Unités pour 1 €</th></tr></thead>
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
                  {FOREIGN.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </Field>
              <Field label="Date du taux" help="Le taux vaut à partir de cette date, jusqu'au suivant.">
                <input type="date" required value={rate.day} onChange={(e) => setRate({ ...rate, day: e.target.value })} />
              </Field>
              <Field label="Unités pour 1 €" help="Exemple : 1,08 signifie 1 € = 1,08 USD. Pour l'ariary, une valeur de l'ordre de plusieurs milliers.">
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
                  {FOREIGN.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </Field>
              <Field label="Date de clôture" help="Le taux utilisé est le dernier taux saisi à cette date ou avant.">
                <input type="date" required value={reval.day} onChange={(e) => setReval({ ...reval, day: e.target.value })} />
              </Field>
              <div className="form-actions"><Button type="submit" variant="primary">Réévaluer</Button></div>
            </form>
          )}
        </Card>
      </div>
    </>
  );
}
