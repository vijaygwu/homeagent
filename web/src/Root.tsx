import { useLocation } from "react-router";
import { App } from "./App";
import { PortalApp } from "./portal/PortalApp";
import { VendorPortalApp } from "./vendor-portal/VendorPortalApp";

/** Whether a path belongs to the owners' app: `/portal` and all under it. */
export function isPortalPath(pathname: string): boolean {
  return pathname === "/portal" || pathname.startsWith("/portal/");
}

/** Whether a path belongs to the vendors' app: `/vendor-portal` and all
 * under it. A path that only begins with those letters is not one. */
export function isVendorPortalPath(pathname: string): boolean {
  return (
    pathname === "/vendor-portal" || pathname.startsWith("/vendor-portal/")
  );
}

/**
 * The three apps that share the address space: every path under
 * /vendor-portal is the vendors' app, every path under /portal the owners'
 * app, and every other path the staff app. The vendors' is asked first,
 * then the owners'. Only one of them is mounted, so the staff app's
 * GET /api/me is never asked on a page of either portal, and neither portal
 * asks the other who is signed in.
 */
export function Root() {
  const { pathname } = useLocation();
  if (isVendorPortalPath(pathname)) {
    return <VendorPortalApp />;
  }
  return isPortalPath(pathname) ? <PortalApp /> : <App />;
}
