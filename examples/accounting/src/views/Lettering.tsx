import { useMemo, useState } from "react";
import { api, fmt } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Empty, Notice, Segmented, useLoad } from "../ui";

export function Lettering() {
  const [account, setAccount] = useState<"411" | "401">("411");
  const [picked, setPicked] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const open = useLoad(() => api.lettingOpen(account), [account]);
  const lettered = useLoad(() => api.lettering(account), [account]);
  const total = useMemo(
    () => (open.data ?? []).filter((l) => picked.includes(l.id)).reduce((s, l) => s + l.amount, 0),
    [open.data, picked],
  );

  const toggle = (id: number) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));

  async function letter() {
    setError(null);
    try {
      await api.letter(picked);
      setPicked([]);
      open.reload();
      lettered.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  async function unletter(code: string) {
    setError(null);
    try {
      await api.unletter(code);
      open.reload();
      lettered.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      <Card title="Lettrage" icon="link" actions={
        <Segmented value={account} onChange={(a) => { setAccount(a); setPicked([]); }} options={[
          { id: "411", label: "Clients (411)" }, { id: "401", label: "Fournisseurs (401)" },
        ]} />
      }>
        {error && <Notice>{error}</Notice>}
        <p className="muted">Cochez des lignes d'un même tiers dont le total est zéro (facture + encaissement, facture + avoir) : elles reçoivent la même lettre.</p>
        {open.data?.length === 0 && <Empty icon="check">Toutes les lignes sont lettrées.</Empty>}
        {open.data && open.data.length > 0 && (
          <table className="table">
            <thead><tr><th /><th>Date</th><th>Tiers</th><th>Libellé</th><th className="num">Montant</th></tr></thead>
            <tbody>
              {open.data.map((l) => (
                <tr key={l.id} className="clickable" onClick={() => toggle(l.id)}>
                  <td><input type="checkbox" checked={picked.includes(l.id)} onChange={() => toggle(l.id)} onClick={(e) => e.stopPropagation()} aria-label="Sélectionner" /></td>
                  <td>{l.date}</td><td>{l.third}</td><td>{l.label}</td><td className="num">{fmt(l.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <footer className="form-actions">
          <span className={total === 0 && picked.length > 1 ? "good" : "muted"}>Sélection : {fmt(total)}</span>
          <Button variant="primary" disabled={picked.length < 2 || total !== 0} onClick={letter}><Icon name="link" size={16} />Lettrer</Button>
        </footer>
      </Card>
      <Card title="Lignes lettrées" icon="check">
        {lettered.data?.length === 0 && <Empty icon="link">Aucune lettre pour l'instant.</Empty>}
        {lettered.data?.map((g) => (
          <div key={g.letter} className="letter-group">
            <div className="letter-head">
              <span className="tag">Lettre {g.letter}</span>
              <Button variant="subtle" onClick={() => unletter(g.letter)}>Délettrer</Button>
            </div>
            <ul className="list">
              {g.lines.map((l, i) => <li key={i}><time>{l.date}</time><span>{l.label}</span><span className="num">{fmt(l.amount)}</span></li>)}
            </ul>
          </div>
        ))}
      </Card>
    </>
  );
}
