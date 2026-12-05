import type { PortalMe } from "./client";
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
  /** The owner pressed "Sign out". */
  press: () => void;
};

/**
 * The header every signed-in page of the portal stands under: the
 * management company's name, the owner's name and "Sign out". While a
 * sign-out is away the button cannot be pressed, so that a second press
 * sends nothing; and where the last one failed, one line directly under
 * the bar says so.
 */
export function PortalHeader({
  owner,
  signOut,
}: {
  owner: PortalMe;
  signOut: SignOut;
}) {
  return (
    <>
      <header className="app-header top">
        <span className="brand">{owner.company.name}</span>
        <span className="who">{owner.person.full_name}</span>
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
