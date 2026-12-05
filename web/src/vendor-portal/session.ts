import {
  type QueryClient,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type VendorMe, vendorApi } from "./client";

// Who is signed in to the vendor's portal is kept under a key of its own:
// the staff app's ["session"] and the owner's portal's are other kinds of
// user, each asked of another endpoint.
export const VENDOR_SESSION_KEY = ["vendor-portal-session"];

/** Every query the vendor's portal makes for the signed-in vendor starts
 * with this. */
export const VENDOR_DATA_KEY = "vendor-portal-data";

/**
 * Remove every query that is cached but the vendor portal's own session's,
 * as the staff app does when a staff member signs out. Called when a vendor
 * signs out, signs in or sets a password, and when a request answers 401,
 * so that one vendor's invoices are never drawn for the next person in the
 * same browser, not even until that person's own answer arrives.
 */
export function forgetCached(queryClient: QueryClient): void {
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== VENDOR_SESSION_KEY[0],
  });
}

/**
 * Get a CSRF cookie, then ask who is signed in to the vendor's portal.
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
async function startVendorSession(
  queryClient: QueryClient,
  asking: { readonly signal: AbortSignal },
): Promise<VendorMe | null> {
  await vendorApi.GET("/api/auth/csrf");
  const { data, response } = await vendorApi.GET("/api/vendor-portal/me");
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
  throw new Error(`GET /api/vendor-portal/me answered ${response.status}`);
}

/**
 * The signed-in vendor: `data` is who they are, or null when nobody is
 * signed in to the vendor's portal. Filled when a page of the vendor's
 * starts, and again at sign-in, when a link sets a password, and at
 * sign-out.
 */
export function useVendorSession() {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: VENDOR_SESSION_KEY,
    queryFn: (asking) => startVendorSession(queryClient, asking),
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });
}
