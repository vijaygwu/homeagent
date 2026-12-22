import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { type PortalUnits, portalApi } from "./client";
import { PORTAL_DATA_KEY } from "./session";

/** Thrown by a query whose request answered 401: the session is gone. */
export class SignedOut extends Error {}

/** When a request of the page answered 401, tell the app, which leads to
 * the portal's own sign-in page. Every signed-in page leaves by this. */
export function useLeaveWhenSignedOut(
  error: Error | null,
  onSignedOut: () => void,
) {
  const signedOut = error instanceof SignedOut;
  useEffect(() => {
    if (signedOut) {
      onSignedOut();
    }
  }, [signedOut, onSignedOut]);
}

/** The homes the owner owns today. Every page that asks which home is
 * meant reads them by this. */
export function usePortalUnits(onSignedOut: () => void) {
  const units = useQuery({
    queryKey: [PORTAL_DATA_KEY, "units"],
    queryFn: async (): Promise<PortalUnits> => {
      const { data, response } = await portalApi.GET("/api/portal/units");
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(`GET /api/portal/units answered ${response.status}`);
    },
  });
  useLeaveWhenSignedOut(units.error, onSignedOut);
  return units;
}
