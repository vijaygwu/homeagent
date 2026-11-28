import { type FormEvent, useState } from "react";
import { api, type StaffUser } from "../api/client";
import { Mark } from "../shell/marks";

function messageFor(status: number, code: string | undefined): string {
  if (status === 401) {
    return "Email or password is wrong";
  }
  if (status === 403 && code === "locked") {
    return "Too many attempts. Try again in 15 minutes.";
  }
  return "Sign-in failed. Reload the page and try again.";
}

export function SignIn({
  onSignedIn,
}: {
  onSignedIn: (user: StaffUser) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const { data, error, response } = await api.POST("/api/auth/login", {
        body: { email, password },
      });
      if (data) {
        onSignedIn(data);
        return;
      }
      setMessage(messageFor(response.status, error?.error));
    } catch {
      setMessage("Could not reach the server. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="signin">
      <Mark />
      <h1>Sign in</h1>
      <form onSubmit={submit}>
        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        {message && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
        <button type="submit" disabled={busy}>
          Sign in
        </button>
      </form>
    </main>
  );
}
