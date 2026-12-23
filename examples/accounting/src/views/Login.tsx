import { useState, type FormEvent } from "react";
import appIcon from "../assets/app-icon.png";
import { api, type User } from "../api";
import { Button, Field, Notice } from "../ui";

/** First run (no users yet): creates the administrator. Otherwise: sign in. */
export function Login({ setup, onSignedIn }: { setup: boolean; onSignedIn: (u: User) => void }) {
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (setup && password !== confirm) {
      setError("the two passwords are different");
      return;
    }
    setBusy(true);
    try {
      const user = setup
        ? await api.setup({ username, full_name: fullName, password })
        : await api.login(username, password);
      onSignedIn(user);
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-screen">
      <form className="login-card" onSubmit={submit} aria-label={setup ? "Premier compte" : "Connexion"}>
        <img src={appIcon} alt="" width={56} height={56} />
        <h1>{setup ? "Bienvenue" : "Connexion"}</h1>
        <p className="muted">
          {setup
            ? "Créez le compte administrateur de ce fichier. Il pourra ensuite créer les autres comptes et leurs rôles."
            : "Entrez vos identifiants pour ouvrir le fichier comptable."}
        </p>
        {error && <Notice>{error}</Notice>}
        <Field label="Identifiant">
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus required />
        </Field>
        {setup && (
          <Field label="Nom complet">
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" />
          </Field>
        )}
        <Field label="Mot de passe">
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete={setup ? "new-password" : "current-password"} required minLength={setup ? 8 : undefined} />
        </Field>
        {setup && (
          <Field label="Confirmer le mot de passe">
            <input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" required />
          </Field>
        )}
        <Button variant="primary" type="submit" disabled={busy}>{setup ? "Créer et ouvrir" : "Se connecter"}</Button>
      </form>
    </div>
  );
}
