import { useEffect, useState, type FormEvent } from "react";
import { api, fmt, parseCents, type Product } from "../api";
import { Button, Card, Dialog, Empty, Field, Notice, useLoad, usePaging } from "../ui";
import { Icon } from "../Icon";

const VAT_RATES = [0, 5.5, 10, 20];

/** The catalogue: items with a default label, price and VAT, picked on invoices and quotes. */
export function Produits() {
  const products = useLoad(() => api.products(), []);
  const pg = usePaging(products.data);
  const [editing, setEditing] = useState<Product | "new" | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setEditing("new");
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  async function remove(p: Product) {
    setError(null);
    try {
      await api.productDelete(p.id);
      products.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      {editing && (
        <ProductDialog product={editing === "new" ? null : editing} onClose={() => setEditing(null)}
          onDone={() => { setEditing(null); products.reload(); }} />
      )}
      <Card title="Articles" icon="catalog">
        {(error || products.error) && <Notice>{error ?? products.error}</Notice>}
        {products.data?.length === 0 && <Empty icon="catalog">Aucun article. Ajoutez vos prestations et produits récurrents.</Empty>}
        {products.data && products.data.length > 0 && (
          <table className="table">
            <thead><tr><th>Code</th><th>Libellé</th><th>Unité</th><th className="num">Prix HT</th><th>TVA</th><th /></tr></thead>
            <tbody>
              {pg.rows.map((p) => (
                <tr key={p.id} className="clickable" onClick={() => setEditing(p)}>
                  <td className="code">{p.code}</td>
                  <td>{p.label}</td>
                  <td>{p.unit}</td>
                  <td className="num">{fmt(p.unit_price)}</td>
                  <td>{p.vat_rate} %</td>
                  <td className="row-actions" onClick={(e) => e.stopPropagation()}>
                    <Button variant="subtle" className="btn-icon" onClick={() => remove(p)} aria-label="Supprimer">
                      <Icon name="trash" size={15} />
                    </Button>
                  </td>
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

function ProductDialog({ product, onClose, onDone }: { product: Product | null; onClose: () => void; onDone: () => void }) {
  const [code, setCode] = useState(product?.code ?? "");
  const [label, setLabel] = useState(product?.label ?? "");
  const [unit, setUnit] = useState(product?.unit ?? "unité");
  const [price, setPrice] = useState(product ? (product.unit_price / 100).toFixed(2) : "");
  const [vat, setVat] = useState(product?.vat_rate ?? 20);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.productSave({
        id: product?.id, code, label, unit, unit_price: parseCents(price) || 0, vat_rate: Math.round(vat),
      });
      onDone();
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <Dialog title={product ? `Article ${product.code}` : "Nouvel article"} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-2">
          <Field label="Code" help="Référence unique de l’article, utilisée sur les factures."><input value={code} onChange={(e) => setCode(e.target.value)} required /></Field>
          <Field label="Unité" help="Unité de vente : pièce, heure, kg…"><input value={unit} onChange={(e) => setUnit(e.target.value)} /></Field>
        </div>
        <Field label="Libellé" help="Désignation de l’article, reprise sur les factures." wide><input value={label} onChange={(e) => setLabel(e.target.value)} required /></Field>
        <div className="grid-2">
          <Field label="Prix HT" help="Prix de vente hors taxes, par unité."><input className="num" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} required /></Field>
          <Field label="TVA" help="Taux de TVA appliqué à l’article sur les factures.">
            <select value={vat} onChange={(e) => setVat(Number(e.target.value))}>
              {VAT_RATES.map((v) => <option key={v} value={v}>{v} %</option>)}
            </select>
          </Field>
        </div>
        <footer className="form-actions">
          <Button onClick={onClose}>Annuler</Button>
          <Button variant="primary" type="submit">Enregistrer</Button>
        </footer>
      </form>
    </Dialog>
  );
}
