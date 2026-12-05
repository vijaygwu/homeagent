import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate, Route, Routes, useNavigate, useParams } from "react-router";
import { Activate } from "./Activate";
import { type PortalMe, portalApi } from "./client";
import { rememberCompany, rememberedSignInPath } from "./company";
import { PortalDues } from "./PortalDues";
import type { SignOut } from "./PortalHeader";
import { PortalHome } from "./PortalHome";
import { NoSignInAddress, PortalSignIn } from "./PortalSignIn";
import { forgetCached, PORTAL_SESSION_KEY, usePortalSession } from "./session";
import { FAILED, LOADING } from "./texts";

/**
 * The owners' app: every path under /portal. It never asks the staff app's
 * GET /api/me, and none of its requests ever leads to the staff sign-in
 * page.
 */
export function PortalApp() {
  // On every path under /portal, once, when the app starts: the CSRF
  // cookie, and then who is signed in to the portal.
  usePortalSession();
  return (
    <Routes>
      {/* The page a link opens is the same whoever is signed in. */}
      <Route path="/portal/activate" element={<Activate />} />
      <Route path="/portal/*" element={<SignedPages />} />
    </Routes>
  );
}

/** The pages that depend on who is signed in to the portal. */
function SignedPages() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const session = usePortalSession();
  // The two facts of a sign-out, which hold on every page of the portal:
  // whether one is away, and whether the last one failed.
  const [signOutAway, setSignOutAway] = useState(false);
  const [signOutFailed, setSignOutFailed] = useState(false);

  if (session.isPending) {
    return <p className="status">{LOADING}</p>;
  }
  if (session.isError) {
    return (
      <p className="status" role="alert">
        {FAILED}
      </p>
    );
  }
  const owner = session.data;

  function signedIn(signedInOwner: PortalMe) {
    // Nothing that was loaded for whoever used this browser before is
    // drawn for this person, not even until their own answers arrive.
    forgetCached(queryClient);
    // Kept in this browser, so that the owner can be led back to their
    // company's sign-in address when the session is over.
    rememberCompany(signedInOwner.company.id);
    queryClient.setQueryData(PORTAL_SESSION_KEY, signedInOwner);
    // The line of a failed sign-out was said of another session.
    setSignOutFailed(false);
    navigate("/portal");
  }

  /** Forget the owner and everything loaded for them, and go to the
   * sign-in address of the company this browser remembers: the portal's
   * own, never the staff one. */
  function leave() {
    forgetCached(queryClient);
    queryClient.setQueryData(PORTAL_SESSION_KEY, null);
    // The line of a failed sign-out was said of the session that is over.
    setSignOutFailed(false);
    navigate(rememberedSignInPath());
  }

  /**
   * Send the sign-out, and leave only where the server answered that the
   * session is ended, 204, or that it is no login of this portal any
   * more, 401. Anything else, and no answer at all, keeps the page as it
   * is: the session may still open these pages, so the browser must not
   * show the sign-in page as if it could not. The CSRF cookie is then
   * asked for once more, since a refusal for a missing or an old token is
   * mended by nothing else a signed-in page does, and the header says
   * that the sign-out failed.
   */
  async function signOut() {
    setSignOutAway(true);
    // The line of the press before goes at this one.
    setSignOutFailed(false);
    let ended = false;
    try {
      const { response } = await portalApi.POST("/api/portal/logout");
      ended = response.status === 204 || response.status === 401;
    } catch {
      // No answer at all.
    }
    if (ended) {
      leave();
    } else {
      try {
        // Whatever it answers, and whether or not it answers.
        await portalApi.GET("/api/auth/csrf");
      } catch {
        // The next press then fails as this one did.
      }
      setSignOutFailed(true);
    }
    setSignOutAway(false);
  }

  const signOutFacts: SignOut = {
    away: signOutAway,
    failed: signOutFailed,
    press: signOut,
  };

  return (
    <Routes>
      <Route
        path="signin/:companyId"
        element={
          owner ? (
            <Navigate to="/portal" replace />
          ) : (
            <CompanySignIn onSignedIn={signedIn} />
          )
        }
      />
      <Route
        path="signin"
        element={
          owner ? <Navigate to="/portal" replace /> : <NoSignInAddress />
        }
      />
      <Route
        index
        element={
          owner ? (
            // A request that answers 401 means the session ended on the
            // server: the owner leaves as if they had signed out.
            <PortalHome
              owner={owner}
              signOut={signOutFacts}
              onSignedOut={leave}
            />
          ) : (
            <Navigate to={rememberedSignInPath()} replace />
          )
        }
      />
      <Route
        path="associations/:associationId/assessments"
        element={
          owner ? (
            // Where the assessments of one association go. It leaves on a
            // 401 as the home does.
            <PortalDues
              owner={owner}
              signOut={signOutFacts}
              onSignedOut={leave}
            />
          ) : (
            // A visitor with no session is led to sign in, as from any
            // address of the portal, and from there to the owner's home.
            <Navigate to={rememberedSignInPath()} replace />
          )
        }
      />
      {/* Any other path under /portal. */}
      <Route path="*" element={<Navigate to="/portal" replace />} />
    </Routes>
  );
}

/** The sign-in page of the company its address names. */
function CompanySignIn({
  onSignedIn,
}: {
  onSignedIn: (owner: PortalMe) => void;
}) {
  const { companyId = "" } = useParams();
  return <PortalSignIn companyId={companyId} onSignedIn={onSignedIn} />;
}
