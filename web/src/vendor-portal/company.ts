// Each management company has a sign-in address of its own for its
// vendors, /vendor-portal/signin/<company id>. The vendor's portal
// remembers the company a vendor last signed in to, in this browser, so
// that it can lead them back to that address when their session is over.
// It is kept under a key of the vendor portal's own: what the owner's
// portal remembers is another login's, and neither reads the other's.

const STORAGE_KEY = "vendor-portal.company";
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Keep the company's id, at sign-in and when a password is set. */
export function rememberCompany(companyId: string): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, companyId);
  } catch {
    // A browser that refuses storage remembers nothing: the vendor is then
    // led to the page that asks for the address they were given.
  }
}

/** The company the browser remembers, or null. Anything that is not an id
 * is not remembered: it could not be an address of a sign-in page. */
export function rememberedCompany(): string | null {
  try {
    const kept = window.localStorage.getItem(STORAGE_KEY);
    return kept !== null && UUID.test(kept) ? kept : null;
  } catch {
    return null;
  }
}

/** The path of a company's sign-in page for its vendors; with no company,
 * the page that says to use the address the management company gave. */
export function signInPath(companyId: string | null): string {
  return companyId === null
    ? "/vendor-portal/signin"
    : `/vendor-portal/signin/${companyId}`;
}

/** Where a visitor with no session is sent: the sign-in page of the company
 * this browser remembers, if it remembers one. */
export function rememberedSignInPath(): string {
  return signInPath(rememberedCompany());
}

/** The whole sign-in address of a company's vendors, as a person would
 * type it: what the staff's vendor page shows for the company. */
export function signInAddress(companyId: string): string {
  return `${window.location.origin}${signInPath(companyId)}`;
}
