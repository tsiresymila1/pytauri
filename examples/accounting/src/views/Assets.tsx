import { useEffect, useState, type FormEvent } from "react";
import { api, fmt, parseCents } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Empty, Field, Notice, useLoad } from "../ui";

export function Assets({ year }: { year: string }) {
  const assets = useLoad(() => api.assets(), []);
  const [creating, setCreating] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  async function book() {
    setError(null);
    setMsg(null);
    try {
      const r = await api.depreciationBook(year);
      setMsg(r.entries.length ? `${r.entries.length} dotation(s) passée(s) au journal ${year}.` : `Déjà passées pour ${year}.`);
      assets.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      {creating && <NewAsset onDone={() => { setCreating(false); assets.reload(); }} onCancel={() => setCreating(false)} />}
      <Card title="Immobilisations" icon="book" actions={
        <Button variant="primary" onClick={book}><Icon name="check" size={16} />Passer les dotations {year}</Button>
      }>
        {error && <Notice>{error}</Notice>}
        {msg && <p className="good">{msg}</p>}
        {assets.data?.length === 0 && <Empty icon="book">Aucune immobilisation. Ajoutez un bien avec le bouton en haut.</Empty>}
        {assets.data && assets.data.length > 0 && (
          <table className="table">
            <thead><tr><th>Bien</th><th>Acquis le</th><th className="num">Coût</th><th className="num">Durée</th><th className="num">Dotation annuelle</th></tr></thead>
            <tbody>
              {assets.data.map((a) => (
                <tr key={a.id}><td>{a.label}</td><td>{a.acquired}</td><td className="num">{fmt(a.cost)}</td>
                  <td className="num">{a.years} ans</td><td className="num">{fmt(a.yearly)}</td></tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted">Amortissement linéaire, année pleine : la dotation de l'année d'acquisition est complète (le prorata n'est pas encore géré).</p>
      </Card>
    </>
  );
}

function NewAsset({ onDone, onCancel }: { onDone: () => void; onCancel: () => void }) {
  const [label, setLabel] = useState("");
  const [acquired, setAcquired] = useState(new Date().toISOString().slice(0, 10));
  const [cost, setCost] = useState("");
  const [years, setYears] = useState("3");
  const [error, setError] = useState<string | null>(null);
  return (
    <Card title="Nouvelle immobilisation" icon="book">
      <form className="form" onSubmit={async (e: FormEvent) => {
        e.preventDefault();
        setError(null);
        try {
          await api.assetCreate({ label, acquired, cost: parseCents(cost) || 0, years: Number(years) });
          onDone();
        } catch (err) { setError(String(err)); }
      }}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Bien" help="Désignation de l’immobilisation (ex. ordinateur portable)."><input value={label} onChange={(e) => setLabel(e.target.value)} required autoFocus /></Field>
          <Field label="Date d'acquisition" help="Date d’entrée du bien. L’amortissement commence à partir de cette date."><input type="date" value={acquired} onChange={(e) => setAcquired(e.target.value)} required /></Field>
          <Field label="Coût HT" help="Prix d’achat hors taxes. Base de l’amortissement."><input className="num" value={cost} placeholder="0,00" onChange={(e) => setCost(e.target.value)} required /></Field>
          <Field label="Durée (ans)" help="Durée d’amortissement linéaire, en années. Ex. 3 pour un matériel informatique."><input className="num" value={years} onChange={(e) => setYears(e.target.value)} required /></Field>
        </div>
        <footer className="form-actions"><Button onClick={onCancel}>Annuler</Button><Button variant="primary" type="submit">Enregistrer</Button></footer>
      </form>
    </Card>
  );
}
