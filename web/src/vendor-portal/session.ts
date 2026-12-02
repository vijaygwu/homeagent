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

/** Get a CSRF cookie, then ask who is signed in to the vendor's portal. */
async function startVendorSession(
  queryClient: QueryClient,
): Promise<VendorMe | null> {
  await vendorApi.GET("/api/auth/csrf");
  const { data, response } = await vendorApi.GET("/api/vendor-portal/me");
  if (data) {
    return data;
  }
  if (response.status === 401) {
    // Nobody is signed in: nothing cached is anybody's to see.
    forgetCached(queryClient);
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
    queryFn: () => startVendorSession(queryClient),
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });
}
