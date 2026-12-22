import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Navigate, Route, Routes, useNavigate, useParams } from "react-router";
import { type VendorMe, vendorApi } from "./client";
import { rememberCompany, rememberedSignInPath } from "./company";
import { forgetCached, useVendorSession, VENDOR_SESSION_KEY } from "./session";
import { closeTabs, openTabs, tellTabs } from "./tabs";
import { FAILED, LOADING } from "./texts";
import { VendorActivate } from "./VendorActivate";
import type { SignOut } from "./VendorHeader";
import { VendorHome } from "./VendorHome";
import { VendorSend } from "./VendorSend";
import { NoSignInAddress, VendorSignIn } from "./VendorSignIn";

/**
 * The vendors' app: every path under /vendor-portal. It never asks the
 * staff app's GET /api/me nor the owner's portal who is signed in, and none
 * of its requests ever leads to the staff sign-in page or to the owner's.
 *
 * Everything it draws stands in one element of the class `vendor-portal`:
 * every rule of the style sheet for these screens begins with that class.
 */
export function VendorPortalApp() {
  // On every path under /vendor-portal, once, when the app starts: the
  // CSRF cookie, and then who is signed in to the vendor's portal.
  useVendorSession();
  return (
    <div className="vendor-portal">
      <Routes>
        {/* The page a link opens is the same whoever is signed in. */}
        <Route path="/vendor-portal/activate" element={<VendorActivate />} />
        <Route path="/vendor-portal/*" element={<SignedPages />} />
      </Routes>
    </div>
  );
}

/** The pages that depend on who is signed in to the vendor's portal. */
function SignedPages() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const session = useVendorSession();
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
      void queryClient.resetQueries({ queryKey: VENDOR_SESSION_KEY });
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
  const vendor = session.data;

  async function signedIn(signedInVendor: VendorMe) {
    sessionsSince.current += 1;
    // An asking that a word of another tab started may be on its way: its
    // answer is older than this sign-in's, and is not to take its place.
    await queryClient.cancelQueries({ queryKey: VENDOR_SESSION_KEY });
    // Nothing that was loaded for whoever used this browser before is
    // drawn for this vendor, not even until their own answers arrive.
    forgetCached(queryClient);
    // Kept in this browser, so that the vendor can be led back to the
    // company's sign-in address when the session is over.
    rememberCompany(signedInVendor.company.id);
    queryClient.setQueryData(VENDOR_SESSION_KEY, signedInVendor);
    // The line of a failed sign-out was said of another session.
    setSignOutFailed(false);
    // The browser's other tabs of this portal show another login's page,
    // or a sign-in page.
    tellTabs(tabs.current);
    navigate("/vendor-portal");
  }

  /** Forget the vendor and everything loaded for them, and go to the
   * sign-in address of the company this browser remembers: the vendor
   * portal's own, never the staff one and never the owner's. */
  async function leave() {
    sessionsSince.current += 1;
    // As in `signedIn`: an older asking's answer is not to sign anybody in
    // again.
    await queryClient.cancelQueries({ queryKey: VENDOR_SESSION_KEY });
    forgetCached(queryClient);
    queryClient.setQueryData(VENDOR_SESSION_KEY, null);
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
      const { response } = await vendorApi.POST("/api/vendor-portal/logout");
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
        await vendorApi.GET("/api/auth/csrf");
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
          vendor ? (
            <Navigate to="/vendor-portal" replace />
          ) : (
            <CompanySignIn onSignedIn={signedIn} />
          )
        }
      />
      <Route
        path="signin"
        element={
          vendor ? (
            <Navigate to="/vendor-portal" replace />
          ) : (
            <NoSignInAddress />
          )
        }
      />
      <Route
        index
        element={
          vendor ? (
            // A request that answers 401 means the session ended on the
            // server: the vendor leaves as if they had signed out.
            <VendorHome
              vendor={vendor}
              signOut={signOutFacts}
              onSignedOut={leave}
            />
          ) : (
            <Navigate to={rememberedSignInPath()} replace />
          )
        }
      />
      <Route
        path="send"
        element={
          vendor ? (
            <VendorSend
              vendor={vendor}
              signOut={signOutFacts}
              onSignedOut={leave}
            />
          ) : (
            <Navigate to={rememberedSignInPath()} replace />
          )
        }
      />
      {/* Any other path under /vendor-portal. */}
      <Route path="*" element={<Navigate to="/vendor-portal" replace />} />
    </Routes>
  );
}

/** The sign-in page of the company its address names. */
function CompanySignIn({
  onSignedIn,
}: {
  onSignedIn: (vendor: VendorMe) => void;
}) {
  const { companyId = "" } = useParams();
  return <VendorSignIn companyId={companyId} onSignedIn={onSignedIn} />;
}
