import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Navigate, Route, Routes, useNavigate, useParams } from "react-router";
import { Activate } from "./Activate";
import { type PortalMe, portalApi } from "./client";
import { rememberCompany, rememberedSignInPath } from "./company";
import { PortalAsk } from "./PortalAsk";
import { PortalChanges } from "./PortalChanges";
import { PortalDues } from "./PortalDues";
import type { SignOut } from "./PortalHeader";
import { PortalHome } from "./PortalHome";
import { NoSignInAddress, PortalSignIn } from "./PortalSignIn";
import { forgetCached, PORTAL_SESSION_KEY, usePortalSession } from "./session";
import { closeTabs, openTabs, tellTabs } from "./tabs";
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
  // How often the session these pages show was set anew since they were
  // mounted: by a word of another tab, by a sign-in that was answered and
  // by `leave()`. A sign-out reads it at its press and says that it failed
  // only where it has not moved since: the line is said of the session the
  // press was made under, and of no other.
  const sessionsSince = useRef(0);
  // The channel to the browser's other tabs of this portal: open while
  // these pages are mounted, and closed when they are not. The tab listens
  // on it and posts its own words on it, so that it never hears itself.
  const tabs = useRef<BroadcastChannel | null>(null);
  useEffect(() => {
    const channel = openTabs(() => {
      // Another tab says that who is signed in may have changed. Nothing
      // this tab cached is known to be the signed-in login's any more, and
      // the line of a failed sign-out was said of the session before. The
      // session's query is reset, so that the app draws what it draws
      // while it first asks who is signed in, and reads nothing else until
      // that is answered. The tab goes nowhere by itself: the routes below
      // say what its address then shows.
      sessionsSince.current += 1;
      forgetCached(queryClient);
      setSignOutFailed(false);
      void queryClient.resetQueries({ queryKey: PORTAL_SESSION_KEY });
    });
    tabs.current = channel;
    return () => {
      tabs.current = null;
      closeTabs(channel);
    };
  }, [queryClient]);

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

  async function signedIn(signedInOwner: PortalMe) {
    sessionsSince.current += 1;
    // An asking that a word of another tab started may be on its way: its
    // answer is older than this sign-in's, and is not to take its place.
    await queryClient.cancelQueries({ queryKey: PORTAL_SESSION_KEY });
    // Nothing that was loaded for whoever used this browser before is
    // drawn for this person, not even until their own answers arrive.
    forgetCached(queryClient);
    // Kept in this browser, so that the owner can be led back to their
    // company's sign-in address when the session is over.
    rememberCompany(signedInOwner.company.id);
    queryClient.setQueryData(PORTAL_SESSION_KEY, signedInOwner);
    // The line of a failed sign-out was said of another session.
    setSignOutFailed(false);
    // The browser's other tabs of this portal show another login's page,
    // or a sign-in page.
    tellTabs(tabs.current);
    navigate("/portal");
  }

  /** Forget the owner and everything loaded for them, and go to the
   * sign-in address of the company this browser remembers: the portal's
   * own, never the staff one. */
  async function leave() {
    sessionsSince.current += 1;
    // As in `signedIn`: an older asking's answer is not to sign anybody in
    // again.
    await queryClient.cancelQueries({ queryKey: PORTAL_SESSION_KEY });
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
    const atThePress = sessionsSince.current;
    let ended = false;
    try {
      const { response } = await portalApi.POST("/api/portal/logout");
      ended = response.status === 204 || response.status === 401;
    } catch {
      // No answer at all.
    }
    if (ended) {
      // The session is over in every tab of this browser: the others are
      // told before this one leaves.
      tellTabs(tabs.current);
      await leave();
    } else {
      try {
        // Whatever it answers, and whether or not it answers.
        await portalApi.GET("/api/auth/csrf");
      } catch {
        // The next press then fails as this one did.
      }
      // Said only of the session the press was made under: where a word was
      // heard, a sign-in was answered or the tab left since, the page shows
      // another session, or none, and the line would stand under that.
      if (sessionsSince.current === atThePress) {
        setSignOutFailed(true);
      }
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
      <Route
        path="ask"
        element={
          owner ? (
            // A question to the company's staff, and what they replied. It
            // leaves on a 401 as the home does.
            <PortalAsk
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
        path="changes"
        element={
          owner ? (
            // A request to change the outside of a home, and what was
            // decided. It leaves on a 401 as the home does.
            <PortalChanges
              owner={owner}
              signOut={signOutFacts}
              onSignedOut={leave}
            />
          ) : (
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
