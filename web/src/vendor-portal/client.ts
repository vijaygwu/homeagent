// The vendor portal's own API client. It sends the CSRF header and does
// nothing else: unlike the staff client it has no rule for a 401, so no
// answer to a vendor's request ever leads to the staff sign-in page. Each
// page of the vendor's decides for itself where a 401 leads.
import createClient, { type Middleware } from "openapi-fetch";
import { csrfToken } from "../api/client";
import type { components, paths } from "../api/schema";

export type VendorMe = components["schemas"]["VendorPortalMeOut"];
export type VendorInvoice = components["schemas"]["VendorPortalInvoiceOut"];
export type VendorInvoicePage =
  components["schemas"]["VendorPortalInvoicePage"];
export type VendorPayment = components["schemas"]["VendorPortalPaymentOut"];
export type VendorSummary = components["schemas"]["VendorPortalSummaryOut"];
export type VendorSubmissionForm =
  components["schemas"]["VendorPortalSubmissionFormOut"];
export type VendorSubmission =
  components["schemas"]["VendorPortalSubmissionOut"];
export type VendorSubmissionList =
  components["schemas"]["VendorPortalSubmissionList"];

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

export const vendorApi = createClient<paths>({
  baseUrl: "",
  credentials: "same-origin",
  // Looked up on each call, so a test can replace the global fetch.
  fetch: (request) => globalThis.fetch(request),
});
vendorApi.use(sendCsrfToken);
