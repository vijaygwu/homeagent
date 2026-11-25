import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router";
import { api, getStartupMe, type StaffUser } from "./api/client";
import { Associations } from "./pages/Associations";
import { AuditLog } from "./pages/AuditLog";
import { SignIn } from "./pages/SignIn";
import { TrialBalance } from "./pages/TrialBalance";

const SESSION_KEY = ["session"];

/** Runs once on start: get a CSRF cookie, then ask who is signed in. */
async function startSession(): Promise<StaffUser | null> {
  await api.GET("/api/auth/csrf");
  const { data, response } = await getStartupMe();
  if (data) {
    return data;
  }
  if (response.status === 401) {
    return null;
  }
  throw new Error(`GET /api/me answered ${response.status}`);
}

export function App() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const session = useQuery({
    queryKey: SESSION_KEY,
    queryFn: startSession,
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });

  if (session.isPending) {
    return <p className="status">Loading…</p>;
  }
  if (session.isError) {
    return (
      <p className="status" role="alert">
        Could not reach the server. Reload the page to try again.
      </p>
    );
  }
  const user = session.data;

  function signedIn(staffUser: StaffUser) {
    queryClient.setQueryData(SESSION_KEY, staffUser);
    navigate("/associations");
  }

  async function signOut() {
    await api.POST("/api/auth/logout");
    // Drop everything the last user loaded, then mark the session as ended.
    queryClient.removeQueries({
      predicate: (query) => query.queryKey[0] !== SESSION_KEY[0],
    });
    queryClient.setQueryData(SESSION_KEY, null);
    navigate("/signin");
  }

  function signedInPage(page: ReactNode) {
    if (!user) {
      // Router navigation, not a document reload.
      return <Navigate to="/signin" replace />;
    }
    return (
      <>
        <header className="app-header">
          <span className="brand">homeagent</span>
          <span className="who">{user.email}</span>
          <button type="button" onClick={signOut}>
            Sign out
          </button>
        </header>
        <main>{page}</main>
      </>
    );
  }

  return (
    <Routes>
      <Route path="/signin" element={<SignIn onSignedIn={signedIn} />} />
      <Route path="/associations" element={signedInPage(<Associations />)} />
      <Route
        path="/associations/:associationId/trial-balance"
        element={signedInPage(<TrialBalance />)}
      />
      <Route path="/audit" element={signedInPage(<AuditLog />)} />
      <Route path="/" element={<Navigate to="/associations" replace />} />
    </Routes>
  );
}
