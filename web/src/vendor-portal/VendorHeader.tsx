import type { VendorMe } from "./client";
import { SIGN_OUT_FAILED } from "./texts";

/**
 * What the header is handed of a sign-out: the two facts the app keeps of
 * one, and the press. They are the app's and no page's, so that they hold
 * on every page the header is drawn on.
 */
export type SignOut = {
  /** A sign-out was sent and is not answered yet. */
  away: boolean;
  /** The last sign-out was not answered as carried out. */
  failed: boolean;
  /** The vendor pressed "Sign out". */
  press: () => void;
};

/**
 * The header the signed-in page of the vendor's portal stands under: the
 * management company's name, the vendor's name and "Sign out". While a
 * sign-out is away the button cannot be pressed, so that a second press
 * sends nothing; and where the last one failed, one line directly under
 * the bar says so.
 */
export function VendorHeader({
  vendor,
  signOut,
}: {
  vendor: VendorMe;
  signOut: SignOut;
}) {
  return (
    <>
      <header className="app-header top">
        <span className="brand">{vendor.company.name}</span>
        <span className="who">{vendor.vendor.name}</span>
        <button type="button" disabled={signOut.away} onClick={signOut.press}>
          Sign out
        </button>
      </header>
      {signOut.failed && (
        <p className="status" role="alert">
          {SIGN_OUT_FAILED}
        </p>
      )}
    </>
  );
}
