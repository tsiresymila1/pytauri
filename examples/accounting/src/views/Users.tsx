import { useState, type FormEvent } from "react";
import { api, type Role, type User } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Field, Notice, useLoad } from "../ui";

const ROLE_HELP: Record<Role, string> = {
  admin: "tout, y compris les comptes",
  accountant: "saisie, factures, clôture, banque",
  reader: "consultation seule",
};

export function Users() {
  const users = useLoad(() => api.users(), []);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  return (
    <>
      {editing && <UserForm user={editing === "new" ? null : editing}
        onDone={() => { setEditing(null); users.reload(); }} onCancel={() => setEditing(null)} />}
      <Card title="Utilisateurs" icon="contacts" actions={
        !editing && <Button variant="primary" onClick={() => setEditing("new")}><Icon name="plus" size={16} />Nouvel utilisateur</Button>
      }>
        {users.error && <Notice>{users.error}</Notice>}
        <table className="table">
          <thead><tr><th>Identifiant</th><th>Nom</th><th>Rôle</th><th>Statut</th><th /></tr></thead>
          <tbody>
            {users.data?.map((u) => (
              <tr key={u.id}>
                <td className="code">{u.username}</td><td>{u.full_name}</td>
                <td><span className="tag">{u.role_label}</span> <span className="muted">{ROLE_HELP[u.role]}</span></td>
                <td>{u.active ? <span className="pill paid">Actif</span> : <span className="pill open">Désactivé</span>}</td>
                <td className="row-actions"><Button variant="subtle" onClick={() => setEditing(u)}><Icon name="edit" size={15} />Modifier</Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </>
  );
}

function UserForm({ user, onDone, onCancel }: { user: User | null; onDone: () => void; onCancel: () => void }) {
  const [username, setUsername] = useState(user?.username ?? "");
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [role, setRole] = useState<Role>(user?.role ?? "reader");
  const [active, setActive] = useState(user?.active ?? true);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.userSave({ id: user?.id, username, full_name: fullName, role, active, password: password || undefined });
      onDone();
    } catch (err) { setError(String(err)); }
  }
  return (
    <Card title={user ? `Compte ${user.username}` : "Nouvel utilisateur"} icon="contacts">
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Identifiant"><input value={username} onChange={(e) => setUsername(e.target.value)} disabled={!!user} required /></Field>
          <Field label="Nom complet"><input value={fullName} onChange={(e) => setFullName(e.target.value)} /></Field>
          <Field label="Rôle">
            <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
              <option value="admin">Administrateur</option>
              <option value="accountant">Comptable</option>
              <option value="reader">Lecture seule</option>
            </select>
          </Field>
          <Field label={user ? "Nouveau mot de passe (facultatif)" : "Mot de passe (8 caractères minimum)"}>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required={!user} autoComplete="new-password" />
          </Field>
        </div>
        <label className="checks"><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} /> Compte actif</label>
        <footer className="form-actions"><Button onClick={onCancel}>Annuler</Button><Button variant="primary" type="submit">Enregistrer</Button></footer>
      </form>
    </Card>
  );
}
