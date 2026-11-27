import { useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { type PortalMe, portalApi } from "./client";
import { forgetCached } from "./session";

function messageFor(status: number, code: string | undefined): string {
  if (status === 401) {
    return "Email or password is wrong";
  }
  if (status === 403 && code === "locked") {
    return "Too many attempts. Try again in 15 minutes.";
  }
  return "Sign-in failed. Reload the page and try again.";
}

/** The sign-in page of one company, at /portal/signin/<company id>. The
 * company's id goes with the email and the password: sign-in looks only at
 * that company's logins. */
export function PortalSignIn({
  companyId,
  onSignedIn,
}: {
  companyId: string;
  onSignedIn: (owner: PortalMe) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const queryClient = useQueryClient();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const { data, error, response } = await portalApi.POST(
        "/api/portal/login",
        { body: { company_id: companyId, email, password } },
      );
      if (data) {
        onSignedIn(data);
        return;
      }
      if (response.status === 401) {
        // As on any 401: nothing cached is kept for the next person.
        forgetCached(queryClient);
      }
      setMessage(messageFor(response.status, error?.error));
    } catch {
      setMessage("Sign-in failed. Reload the page and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="signin">
      <h1>Sign in</h1>
      <form onSubmit={submit}>
        <label htmlFor="portal-email">Email</label>
        <input
          id="portal-email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <label htmlFor="portal-password">Password</label>
        <input
          id="portal-password"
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

/** /portal/signin with no company: there is nothing to sign in to. */
export function NoSignInAddress() {
  return (
    <main className="signin">
      <h1>Sign in</h1>
      <p className="status">
        Use the sign-in address your management company gave you.
      </p>
    </main>
  );
}
