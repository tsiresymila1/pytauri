import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, fmt, type Account, type Kind } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Empty, Field, Notice, Segmented, useLoad, usePaging, notify } from "../ui";

const KIND_LABEL: Record<Kind, string> = {
  asset: "Actif", liability: "Passif", equity: "Capitaux", revenue: "Produit", expense: "Charge",
};
const CLASSES = [
  { id: "all", label: "Toutes" }, { id: "1", label: "1 · Capitaux" }, { id: "2", label: "2 · Immobilisations" },
  { id: "4", label: "4 · Tiers" }, { id: "5", label: "5 · Financier" }, { id: "6", label: "6 · Charges" },
  { id: "7", label: "7 · Produits" },
];

export function Accounts({ year }: { year: string }) {
  const accounts = useLoad(() => api.accounts(), []);
  const balances = useLoad(() => api.trialBalance(year), [year]);
  const [cls, setCls] = useState("all");
  const [editing, setEditing] = useState<Account | "new" | null>(null);

  useEffect(() => {
    const open = () => setEditing("new");
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  const rows = useMemo(() => {
    const bal = new Map((balances.data ?? []).map((r) => [r.code, r]));
    return (accounts.data ?? [])
      .filter((a) => cls === "all" || a.code.startsWith(cls))
      .map((a) => {
        const t = bal.get(a.code);
        const debit = t?.debit ?? 0;
        const credit = t?.credit ?? 0;
        const natural = a.kind === "asset" || a.kind === "expense" ? debit - credit : credit - debit;
        return { ...a, debit, credit, balance: natural };
      });
  }, [accounts.data, balances.data, cls]);
  const pg = usePaging(rows);

  return (
    <>
      {editing && (
        <AccountForm account={editing === "new" ? null : editing}
          onDone={() => { setEditing(null); accounts.reload(); balances.reload(); }}
          onCancel={() => setEditing(null)} />
      )}
      <Card title="Plan comptable" icon="list" actions={
        <Segmented value={cls} onChange={setCls} options={CLASSES.map((c) => ({ id: c.id, label: c.label }))} />
      }>
        {accounts.error && <Notice>{accounts.error}</Notice>}
        {rows.length === 0 && <Empty icon="list">Aucun compte dans cette classe.</Empty>}
        {rows.length > 0 && (
          <table className="table">
            <thead><tr><th>Code</th><th>Intitulé</th><th>Nature</th><th className="num">Débit</th><th className="num">Crédit</th><th className="num">Solde</th><th /></tr></thead>
            <tbody>
              {pg.rows.map((a) => (
                <tr key={a.id}>
                  <td className="code">{a.code}</td>
                  <td>{a.name}</td>
                  <td><span className="tag">{KIND_LABEL[a.kind]}</span></td>
                  <td className="num">{a.debit ? fmt(a.debit) : ""}</td>
                  <td className="num">{a.credit ? fmt(a.credit) : ""}</td>
                  <td className="num">{a.balance ? fmt(a.balance) : ""}</td>
                  <td><Button variant="subtle" onClick={() => setEditing(a)} aria-label="Modifier"><Icon name="edit" size={15} /></Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {pg.pager}
      </Card>
    </>
  );
}

function AccountForm({ account, onDone, onCancel }: { account: Account | null; onDone: () => void; onCancel: () => void }) {
  const [code, setCode] = useState(account?.code ?? "");
  const [name, setName] = useState(account?.name ?? "");
  const [kind, setKind] = useState<Kind>(account?.kind ?? "expense");
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.accountSave({ code, name, kind });
      notify(`Compte ${code} enregistré.`);
      onDone();
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <Card title={account ? `Compte ${account.code}` : "Nouveau compte"} icon="list">
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Code" help="Numéro du compte (3 à 10 chiffres). Le premier chiffre indique la classe : 1 capitaux, 2 immobilisations, 3 stocks, 4 tiers, 5 trésorerie, 6 charges, 7 produits."><input value={code} onChange={(e) => setCode(e.target.value)} required disabled={!!account} inputMode="numeric" /></Field>
          <Field label="Intitulé" help="Nom du compte, affiché dans le journal et les rapports."><input value={name} onChange={(e) => setName(e.target.value)} required autoFocus /></Field>
          <Field label="Nature" help="Sens normal du compte : actif, passif, capitaux, produit ou charge. Il ne peut pas changer une fois le compte créé.">
            <select value={kind} onChange={(e) => setKind(e.target.value as Kind)} disabled={!!account}>
              {(Object.keys(KIND_LABEL) as Kind[]).map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
            </select>
          </Field>
        </div>
        <footer className="form-actions">
          <Button onClick={onCancel}>Annuler</Button>
          <Button variant="primary" type="submit">Enregistrer</Button>
        </footer>
      </form>
    </Card>
  );
}
