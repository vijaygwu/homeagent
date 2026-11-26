import { useQuery } from "@tanstack/react-query";
import { type PortalMe, portalApi } from "./client";

// Who is signed in to the portal is kept under a key of its own: the staff
// app's ["session"] is another kind of user, asked of another endpoint.
export const PORTAL_SESSION_KEY = ["portal-session"];

/** Every query the portal makes for the signed-in owner starts with this,
 * so that signing out can drop them all. */
export const PORTAL_DATA_KEY = "portal-data";

/** Get a CSRF cookie, then ask who is signed in to the portal. */
async function startPortalSession(): Promise<PortalMe | null> {
  await portalApi.GET("/api/auth/csrf");
  const { data, response } = await portalApi.GET("/api/portal/me");
  if (data) {
    return data;
  }
  if (response.status === 401) {
    return null;
  }
  throw new Error(`GET /api/portal/me answered ${response.status}`);
}

/**
 * The signed-in owner: `data` is who they are, or null when nobody is
 * signed in to the portal. Filled when a portal page starts, and again at
 * sign-in, when a link sets a password, and at sign-out.
 */
export function usePortalSession() {
  return useQuery({
    queryKey: PORTAL_SESSION_KEY,
    queryFn: startPortalSession,
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });
}
