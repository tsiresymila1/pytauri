import { useState, type FormEvent } from "react";
import { api, fmt, parseCents, today, type Ca3FrResult } from "../api";
import { Button, Card, Field, Hint, HelpPopover, Notice } from "../ui";

/** Each box of the CA3 with its label and a short help text. Numbers follow the official notice. */
const BOXES: { box: string; label: string; help: string; group?: "due" | "credit" | "pay" }[] = [
  { box: "A1", label: "Chiffre d'affaires HT", help: "Montant HT de toutes les opérations taxables de la période." },
  { box: "08", label: "Base HT taux normal 20 %", help: "Base imposable au taux normal. À confirmer avec l'expert-comptable." },
  { box: "09", label: "TVA taux normal 20 %", help: "TVA calculée sur la base ci-dessus. À confirmer avec l'expert-comptable." },
  { box: "16", label: "TVA brute", help: "Total de la TVA collectée sur la période, tous taux confondus.", group: "due" },
  { box: "19", label: "TVA déductible sur immobilisations", help: "TVA sur les achats d'immobilisations (compte 44562).", group: "due" },
  { box: "20", label: "TVA déductible sur biens et services", help: "TVA sur les autres achats (compte 44566).", group: "due" },
  { box: "21", label: "Régularisations", help: "Avoirs reçus, corrections. Saisie manuelle à venir.", group: "due" },
  { box: "22", label: "Crédit reporté de la déclaration précédente", help: "Le crédit de TVA non remboursé de la période précédente (ligne 27 du dépôt précédent).", group: "due" },
  { box: "23", label: "Total TVA déductible", help: "Somme des lignes 19, 20, 21 et 22.", group: "due" },
  { box: "TD", label: "TVA due", help: "TVA brute (16) moins TVA déductible (23), si le résultat est positif.", group: "due" },
  { box: "25", label: "Crédit de TVA", help: "Si la TVA déductible dépasse la TVA brute : le crédit de la période.", group: "credit" },
  { box: "26", label: "Remboursement demandé", help: "Part du crédit que vous demandez à être remboursée. Seuil : 760 € (mensuel ou trimestriel), 150 € (annuel).", group: "credit" },
  { box: "27", label: "Crédit à reporter", help: "Crédit non remboursé, reporté sur la ligne 22 de la déclaration suivante.", group: "credit" },
  { box: "X5", label: "Accise sur l'énergie imputée", help: "Crédit d'accise imputé sur la TVA due, dans la limite de la ligne TD.", group: "pay" },
  { box: "28", label: "TVA nette due", help: "TVA due (TD) moins l'accise imputée (X5). Jamais négative.", group: "pay" },
  { box: "29", label: "Taxes assimilées", help: "Autres taxes déclarées sur la même déclaration (annexe 3310-A).", group: "pay" },
  { box: "32", label: "Total à payer", help: "TVA nette due (28) plus taxes assimilées (29).", group: "pay" },
];

const fmtDate = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("fr-FR");

/** The CA3 return of a period, computed from the books. A calculation aid, not a filing. */
export function Ca3() {
  const first = today().slice(0, 8) + "01";
  const [period, setPeriod] = useState({ start: first, end: today() });
  const [amounts, setAmounts] = useState({ carried: "", refund: "", excise: "", taxes: "" });
  const [result, setResult] = useState<Ca3FrResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function compute(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const cents = (v: string) => (v.trim() === "" ? 0 : parseCents(v));
    const vals = [cents(amounts.carried), cents(amounts.refund), cents(amounts.excise), cents(amounts.taxes)];
    if (vals.some((v) => Number.isNaN(v))) {
      setError("Un montant est invalide : utilisez des chiffres, par exemple 1 250,00.");
      return;
    }
    setBusy(true);
    try {
      setResult(await api.ca3Fr({
        start: period.start, end: period.end,
        carried_credit: vals[0], refund_requested: vals[1], excise_credit: vals[2], taxes_assimilees: vals[3],
      }));
    } catch (err) {
      setError(String(err));
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Hint tone="warn">
        Ce calcul reprend les règles de la notice officielle de la CA3, à partir de vos factures et de vos écritures.
        Il ne remplace pas la déclaration : les cases marquées « à confirmer » doivent être vérifiées avec votre
        expert-comptable avant la télédéclaration sur impots.gouv.fr.
      </Hint>
      {error && <Notice>{error}</Notice>}
      <Card title="Période" icon="calendar">
        <form onSubmit={compute} className="form grid-3">
          <Field label="Du" help="Premier jour de la période de déclaration (en général le mois).">
            <input type="date" required value={period.start} onChange={(e) => setPeriod({ ...period, start: e.target.value })} />
          </Field>
          <Field label="Au" help="Dernier jour de la période.">
            <input type="date" required value={period.end} onChange={(e) => setPeriod({ ...period, end: e.target.value })} />
          </Field>
          <Field label="Crédit reporté (€)" help="Crédit de la déclaration précédente, ligne 27 de ce dépôt. Laissez vide si aucun.">
            <input inputMode="decimal" value={amounts.carried} onChange={(e) => setAmounts({ ...amounts, carried: e.target.value })} />
          </Field>
          <Field label="Remboursement demandé (€)" help="Montant du crédit dont vous demandez le remboursement (ligne 26).">
            <input inputMode="decimal" value={amounts.refund} onChange={(e) => setAmounts({ ...amounts, refund: e.target.value })} />
          </Field>
          <Field label="Accise imputée (€)" help="Crédit d'accise sur l'énergie à imputer sur la TVA (ligne X5). Laissez vide si aucun.">
            <input inputMode="decimal" value={amounts.excise} onChange={(e) => setAmounts({ ...amounts, excise: e.target.value })} />
          </Field>
          <Field label="Taxes assimilées (€)" help="Autres taxes à payer avec la TVA (ligne 29). Laissez vide si aucune.">
            <input inputMode="decimal" value={amounts.taxes} onChange={(e) => setAmounts({ ...amounts, taxes: e.target.value })} />
          </Field>
          <div className="form-actions">
            <Button type="submit" variant="primary" disabled={busy}>{busy ? "Calcul…" : "Calculer la CA3"}</Button>
          </div>
        </form>
      </Card>
      {result && (
        <>
          <Card title={`CA3 du ${fmtDate(result.start)} au ${fmtDate(result.end)}`} icon="invoice">
            <table className="table">
              <thead>
                <tr><th scope="col">Case</th><th scope="col">Libellé</th><th scope="col" className="num">Montant</th></tr>
              </thead>
              <tbody>
                {BOXES.filter((b) => b.box in result.lines).map((b) => (
                  <tr key={b.box} className={b.box === "32" || b.box === "28" ? "total" : undefined}>
                    <td><span className="code">{b.box}</span></td>
                    <td>
                      {b.label} <HelpPopover text={b.help} label={`Aide : ${b.label}`} />
                    </td>
                    <td className="num">{fmt(result.lines[b.box])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          {result.unconfirmed.length > 0 && (
            <Notice>
              À vérifier avant dépôt : {result.unconfirmed.join(" ; ")}.
            </Notice>
          )}
        </>
      )}
    </>
  );
}
