import { useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { type VendorMe, vendorApi } from "./client";
import { rememberCompany } from "./company";
import { forgetCached, useVendorSession, VENDOR_SESSION_KEY } from "./session";
import { tellTabsOnce } from "./tabs";

const DEAD_LINK =
  "This link has expired or has already been used. Ask the management company for a new one.";
const EMAIL_TAKEN =
  "This email already has a login. Ask the management company for help.";
const FAILED = "Could not set the password. Reload the page and try again.";
const MISMATCH = "The two passwords are not the same.";

/** The token of a link, from the part of the address after `#`. */
function tokenFrom(hash: string): string | null {
  const token = new URLSearchParams(hash.replace(/^#/, "")).get("token");
  return token ? token : null;
}

/** What the page knows about the link it was opened with. */
type Link =
  | { state: "asking" }
  | { state: "usable"; email: string }
  | { state: "dead" }
  | { state: "failed" };

/**
 * The page a vendor's invite link opens: it says whose password is being
 * set and sets it. Who is signed in plays no part in it: it works the same
 * for a visitor who is signed in, and setting the password signs in as the
 * link's vendor.
 */
export function VendorActivate() {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // Read once, when the page first opens, and kept in memory only, as
  // state: it is still held when React mounts the page a second time, as
  // its strict mode does in development, by which time the address no
  // longer has it.
  const [token] = useState(() => tokenFrom(location.hash));
  const [link, setLink] = useState<Link>(
    token === null ? { state: "dead" } : { state: "asking" },
  );
  const [password, setPassword] = useState("");
  const [repeated, setRepeated] = useState("");
  // One sentence of the page's own, or the list of what the server said is
  // wrong with the password.
  const [problem, setProblem] = useState<string | string[] | null>(null);
  const [busy, setBusy] = useState(false);
  // The vendor's portal asks for the CSRF cookie and then who is signed in,
  // once, when it starts, on this path as on every other. This page waits
  // for that, because its own requests need the cookie; who it was does not
  // matter to it.
  const session = useVendorSession();
  const started = session.isSuccess;

  // At once, the token is taken out of the address, so that it is not left
  // in the address bar or in the back and forward history.
  useEffect(() => {
    if (location.hash !== "") {
      navigate("/vendor-portal/activate", { replace: true });
    }
  }, [location.hash, navigate]);

  // Ask whose link this is, once the vendor's portal has started.
  useEffect(() => {
    if (token === null || !started) {
      return;
    }
    let left = false;
    async function ask(asked: string) {
      try {
        const { data, response } = await vendorApi.POST(
          "/api/vendor-portal/invite",
          { body: { token: asked } },
        );
        if (left) {
          return;
        }
        if (data) {
          setLink({ state: "usable", email: data.email });
        } else {
          setLink({ state: response.status === 404 ? "dead" : "failed" });
        }
      } catch {
        if (!left) {
          setLink({ state: "failed" });
        }
      }
    }
    ask(token);
    return () => {
      left = true;
    };
  }, [token, started]);

  async function signedIn(vendor: VendorMe) {
    // Whoever was signed in to the vendor's portal before is not any more:
    // drop what was loaded for them, and any answer still on its way about
    // them.
    await queryClient.cancelQueries({ queryKey: VENDOR_SESSION_KEY });
    forgetCached(queryClient);
    queryClient.setQueryData(VENDOR_SESSION_KEY, vendor);
    // Kept in this browser, so that the vendor can be led back to the
    // company's sign-in address when the session is over.
    rememberCompany(vendor.company.id);
    // The browser's other tabs of this portal are told that who is signed
    // in has changed. This page does not listen, so it holds no channel:
    // one is made for the word and closed, before the portal's first page
    // opens its own, which so does not hear it.
    tellTabsOnce();
    navigate("/vendor-portal");
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (token === null || busy) {
      return;
    }
    // Checked before anything is sent.
    if (password !== repeated) {
      setProblem(MISMATCH);
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      const { data, error, response } = await vendorApi.POST(
        "/api/vendor-portal/activate",
        { body: { token, password } },
      );
      if (data) {
        await signedIn(data);
        return;
      }
      if (response.status === 404) {
        setLink({ state: "dead" });
      } else if (
        response.status === 400 &&
        error &&
        "messages" in error &&
        error.messages.length > 0
      ) {
        setProblem(error.messages);
      } else if (response.status === 409) {
        setProblem(EMAIL_TAKEN);
      } else {
        setProblem(FAILED);
      }
    } catch {
      setProblem(FAILED);
    } finally {
      setBusy(false);
    }
  }

  // The vendor's portal could not start: nothing can be asked about the
  // link.
  if (link.state === "asking" && session.isError) {
    return (
      <main className="signin">
        <p className="error" role="alert">
          {FAILED}
        </p>
      </main>
    );
  }
  if (link.state === "asking") {
    return (
      <main className="signin">
        <p className="status">Loading…</p>
      </main>
    );
  }
  if (link.state !== "usable") {
    return (
      <main className="signin">
        <p className="error" role="alert">
          {link.state === "dead" ? DEAD_LINK : FAILED}
        </p>
      </main>
    );
  }
  return (
    <main className="signin">
      <h1>Set a password for {link.email}</h1>
      <form onSubmit={submit}>
        <label htmlFor="new-password">Password</label>
        <input
          id="new-password"
          type="password"
          autoComplete="new-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <label htmlFor="repeat-password">Repeat password</label>
        <input
          id="repeat-password"
          type="password"
          autoComplete="new-password"
          required
          value={repeated}
          onChange={(event) => setRepeated(event.target.value)}
        />
        {problem !== null && (
          <div className="error" role="alert">
            {typeof problem === "string" ? (
              problem
            ) : (
              <ul>
                {problem.map((message) => (
                  <li key={message}>{message}</li>
                ))}
              </ul>
            )}
          </div>
        )}
        <button type="submit" disabled={busy}>
          Set password
        </button>
      </form>
    </main>
  );
}
