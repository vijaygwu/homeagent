import { useQueryClient } from "@tanstack/react-query";
import { Navigate, Route, Routes, useNavigate, useParams } from "react-router";
import { type VendorMe, vendorApi } from "./client";
import { rememberCompany, rememberedSignInPath } from "./company";
import { forgetCached, useVendorSession, VENDOR_SESSION_KEY } from "./session";
import { FAILED, LOADING } from "./texts";
import { VendorActivate } from "./VendorActivate";
import { VendorHome } from "./VendorHome";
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

  function signedIn(signedInVendor: VendorMe) {
    // Nothing that was loaded for whoever used this browser before is
    // drawn for this vendor, not even until their own answers arrive.
    forgetCached(queryClient);
    // Kept in this browser, so that the vendor can be led back to the
    // company's sign-in address when the session is over.
    rememberCompany(signedInVendor.company.id);
    queryClient.setQueryData(VENDOR_SESSION_KEY, signedInVendor);
    navigate("/vendor-portal");
  }

  /** Forget the vendor and everything loaded for them, and go to the
   * sign-in address of the company this browser remembers: the vendor
   * portal's own, never the staff one and never the owner's. */
  function leave() {
    forgetCached(queryClient);
    queryClient.setQueryData(VENDOR_SESSION_KEY, null);
    navigate(rememberedSignInPath());
  }

  async function signOut() {
    await vendorApi.POST("/api/vendor-portal/logout");
    leave();
  }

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
              onSignOut={signOut}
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
