import { useState } from "react";
import { api, fmt, type Reconciliation } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Field, Notice, Stat } from "../ui";

const EXAMPLE = "date;libellé;montant\n2026-01-10;Loyer;-1 440,00\n2026-01-12;Client X;1 200,00\n";

export function Bank() {
  const [text, setText] = useState("");
  const [info, setInfo] = useState<string | null>(null);
  const [result, setResult] = useState<Reconciliation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run<T>(fn: () => Promise<T>, onOk: (v: T) => void) {
    setError(null);
    setBusy(true);
    try {
      onOk(await fn());
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Card title="Importer un relevé" icon="upload" actions={<Button variant="subtle" onClick={() => setText(EXAMPLE)}>Exemple</Button>}>
        <form className="form" onSubmit={(e) => { e.preventDefault(); run(() => api.bankImport(text), (r) => {
          setInfo(`${r.added} ligne(s) ajoutée(s) sur ${r.read} lue(s) (les doublons sont ignorés).`); setText(""); }); }}>
          {error && <Notice>{error}</Notice>}
          {info && <p className="good">{info}</p>}
          <Field label="Relevé (CSV : date;libellé;montant, montant négatif pour un débit)" wide>
            <textarea className="mono" rows={6} value={text} onChange={(e) => setText(e.target.value)}
              placeholder="Collez ici le relevé de votre banque" />
          </Field>
          <div className="form-actions">
            <Button variant="primary" type="submit" disabled={busy || !text.trim()}><Icon name="upload" size={16} />Importer</Button>
          </div>
        </form>
      </Card>

      <Card title="Rapprochement" icon="link" actions={
        <Button variant="primary" disabled={busy} onClick={() => run(() => api.bankReconcile(), setResult)}><Icon name="link" size={16} />Rapprocher</Button>
      }>
        {!result && <p className="muted">Associe chaque ligne du relevé à une écriture du compte 512 (même montant, date à 5 jours près).</p>}
        {result && (
          <>
            <div className="stats">
              <Stat label="Rapprochées" value={String(result.matched)} tone="good" icon="check" />
              <Stat label="Sans écriture" value={String(result.unmatched_bank.length)} tone={result.unmatched_bank.length ? "bad" : undefined} icon="warning" />
              <Stat label="Écritures sans relevé" value={String(result.unmatched_book.length)} icon="journal" />
              <Stat label="Total du relevé" value={fmt(result.statement_total)} icon="bank" />
            </div>
            <div className="grid-2">
              <div>
                <h3 className="subhead">Lignes du relevé sans écriture</h3>
                {result.unmatched_bank.length === 0 ? <p className="muted">Aucune.</p> : (
                  <table className="table compact"><tbody>
                    {result.unmatched_bank.map((r) => (
                      <tr key={r.id}><td>{r.date}</td><td>{r.label}</td><td className="num">{fmt(r.amount)}</td></tr>
                    ))}
                  </tbody></table>
                )}
              </div>
              <div>
                <h3 className="subhead">Écritures du 512 sans ligne de relevé</h3>
                {result.unmatched_book.length === 0 ? <p className="muted">Aucune.</p> : (
                  <table className="table compact"><tbody>
                    {result.unmatched_book.map((r, i) => (
                      <tr key={i}><td>{r.date}</td><td>{r.label}</td><td className="num">{fmt(r.amount)}</td></tr>
                    ))}
                  </tbody></table>
                )}
              </div>
            </div>
          </>
        )}
      </Card>
    </>
  );
}
