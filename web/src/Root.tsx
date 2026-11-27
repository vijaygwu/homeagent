import { useLocation } from "react-router";
import { App } from "./App";
import { PortalApp } from "./portal/PortalApp";

/** Whether a path belongs to the owners' app: `/portal` and all under it. */
export function isPortalPath(pathname: string): boolean {
  return pathname === "/portal" || pathname.startsWith("/portal/");
}

/**
 * The two apps that share the address space: every path under /portal is
 * the owners' app, and every other path the staff app. Only one of them is
 * mounted, so the staff app's GET /api/me is never asked on a portal page.
 */
export function Root() {
  const { pathname } = useLocation();
  return isPortalPath(pathname) ? <PortalApp /> : <App />;
}
