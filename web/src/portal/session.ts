import {
  type QueryClient,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type PortalMe, portalApi } from "./client";

// Who is signed in to the portal is kept under a key of its own: the staff
// app's ["session"] is another kind of user, asked of another endpoint.
export const PORTAL_SESSION_KEY = ["portal-session"];

/** Every query the portal makes for the signed-in owner starts with this. */
export const PORTAL_DATA_KEY = "portal-data";

/**
 * Remove every query that is cached but the portal's own session's, as the
 * staff app does when a staff member signs out. Called when a person signs
 * out, signs in or sets a password, and when a request answers 401, so that
 * one person's homes are never drawn for the next person in the same
 * browser, not even until that person's own answer arrives.
 */
export function forgetCached(queryClient: QueryClient): void {
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== PORTAL_SESSION_KEY[0],
  });
}

/** Get a CSRF cookie, then ask who is signed in to the portal. */
async function startPortalSession(
  queryClient: QueryClient,
): Promise<PortalMe | null> {
  await portalApi.GET("/api/auth/csrf");
  const { data, response } = await portalApi.GET("/api/portal/me");
  if (data) {
    return data;
  }
  if (response.status === 401) {
    // Nobody is signed in: nothing cached is anybody's to see.
    forgetCached(queryClient);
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
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: PORTAL_SESSION_KEY,
    queryFn: () => startPortalSession(queryClient),
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });
}
