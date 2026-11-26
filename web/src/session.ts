import { useQuery } from "@tanstack/react-query";
import { api, getStartupMe, type StaffUser } from "./api/client";

export const SESSION_KEY = ["session"];

/** Runs once on start: get a CSRF cookie, then ask who is signed in. */
async function startSession(): Promise<StaffUser | null> {
  await api.GET("/api/auth/csrf");
  const { data, response } = await getStartupMe();
  if (data) {
    return data;
  }
  if (response.status === 401) {
    return null;
  }
  throw new Error(`GET /api/me answered ${response.status}`);
}

/**
 * The signed-in user: `data` is the user, or null when nobody is signed in.
 * Every caller shares the one ["session"] query, which the app fills when it
 * starts and again at sign-in and sign-out, so a page that asks who is
 * signed in makes no request of its own.
 */
export function useSession() {
  return useQuery({
    queryKey: SESSION_KEY,
    queryFn: startSession,
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });
}
