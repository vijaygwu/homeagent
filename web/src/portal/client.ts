// The owner portal's own API client. It sends the CSRF header and does
// nothing else: unlike the staff client it has no rule for a 401, so no
// answer to an owner's request ever leads to the staff sign-in page. Each
// portal page decides for itself where a 401 leads.
import createClient, { type Middleware } from "openapi-fetch";
import { csrfToken } from "../api/client";
import type { components, paths } from "../api/schema";

export type PortalMe = components["schemas"]["PortalMeOut"];
export type PortalUnit = components["schemas"]["PortalUnitOut"];
export type PortalUnits = components["schemas"]["PortalUnitsOut"];
export type ActivityItem = components["schemas"]["ActivityItemOut"];
export type ActivityPage = components["schemas"]["ActivityPage"];
export type PortalQuestion = components["schemas"]["PortalQuestionOut"];
export type PortalQuestionPage = components["schemas"]["PortalQuestionPage"];
export type PortalChange = components["schemas"]["PortalArchitecturalOut"];
export type PortalChangePage = components["schemas"]["PortalArchitecturalPage"];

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

export const portalApi = createClient<paths>({
  baseUrl: "",
  credentials: "same-origin",
  // Looked up on each call, so a test can replace the global fetch.
  fetch: (request) => globalThis.fetch(request),
});
portalApi.use(sendCsrfToken);
