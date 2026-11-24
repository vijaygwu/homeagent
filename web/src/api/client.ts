import { QueryClient } from "@tanstack/react-query";
import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

export type StaffUser = components["schemas"]["StaffUserOut"];
export type Association = components["schemas"]["AssociationOut"];

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
  },
});

/** The csrftoken cookie as it is right now, or undefined if it is not set. */
export function csrfToken(): string | undefined {
  for (const pair of document.cookie.split("; ")) {
    const separator = pair.indexOf("=");
    if (pair.slice(0, separator) === "csrftoken") {
      return decodeURIComponent(pair.slice(separator + 1));
    }
  }
  return undefined;
}

// The token is read on every request, never cached: it changes at sign-in.
const sendCsrfToken: Middleware = {
  onRequest({ request }) {
    if (request.method !== "GET") {
      const token = csrfToken();
      if (token) {
        request.headers.set("X-CSRFToken", token);
      }
    }
    return request;
  },
};

// A 401 means the session is gone: forget what was loaded and start again at
// the sign-in page. A failed login is the one signed-out 401 that is expected.
const leaveWhenSignedOut: Middleware = {
  onResponse({ response, schemaPath }) {
    if (response.status === 401 && schemaPath !== "/api/auth/login") {
      queryClient.clear();
      // Already there: redirecting again could loop.
      if (window.location.pathname !== "/signin") {
        window.location.assign("/signin");
      }
    }
    return response;
  },
};

function newClient() {
  return createClient<paths>({
    baseUrl: "",
    credentials: "same-origin",
    // Looked up on each call, so a test can replace the global fetch.
    fetch: (request) => globalThis.fetch(request),
  });
}

/** The API client for everything except the startup session check. */
export const api = newClient();
api.use(sendCsrfToken, leaveWhenSignedOut);

const startupApi = newClient();
startupApi.use(sendCsrfToken);

/**
 * The GET /api/me made once when the app starts. A 401 here is the normal
 * answer for a visitor who has not signed in, so it neither clears the cache
 * nor reloads the document; the caller routes to the sign-in page.
 */
export function getStartupMe() {
  return startupApi.GET("/api/me");
}
