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

/**
 * Get a CSRF cookie, then ask who is signed in to the portal.
 *
 * `asking` holds the asking's own signal, which the cache aborts where the
 * asking is cancelled: by a sign-in or a sign-out that was answered while
 * it was on its way, or by a later asking. A cancelled asking still runs
 * to its end, and its answer is taken by nobody; so it forgets nothing
 * either, or an older asking that is answered 401 after a sign-in would
 * take away the readings the new login's page has begun.
 *
 * The signal is read where it is looked at and not before. The cache
 * takes an asking whose signal was read for one it may cancel when its
 * last listener leaves, and React's strict mode, in development, takes
 * every listener away for a moment as the app is mounted: read at the
 * start, the signal would have the portal ask twice at every page load
 * there.
 */
async function startPortalSession(
  queryClient: QueryClient,
  asking: { readonly signal: AbortSignal },
): Promise<PortalMe | null> {
  await portalApi.GET("/api/auth/csrf");
  const { data, response } = await portalApi.GET("/api/portal/me");
  if (data) {
    return data;
  }
  if (response.status === 401) {
    if (!asking.signal.aborted) {
      // Nobody is signed in: nothing cached is anybody's to see.
      forgetCached(queryClient);
    }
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
    queryFn: (asking) => startPortalSession(queryClient, asking),
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });
}
