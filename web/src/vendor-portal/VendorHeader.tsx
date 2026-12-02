import type { VendorMe } from "./client";

/**
 * The header the signed-in page of the vendor's portal stands under: the
 * management company's name, the vendor's name and "Sign out".
 */
export function VendorHeader({
  vendor,
  onSignOut,
}: {
  vendor: VendorMe;
  /** The vendor pressed "Sign out". */
  onSignOut: () => void;
}) {
  return (
    <header className="app-header top">
      <span className="brand">{vendor.company.name}</span>
      <span className="who">{vendor.vendor.name}</span>
      <button type="button" onClick={onSignOut}>
        Sign out
      </button>
    </header>
  );
}
