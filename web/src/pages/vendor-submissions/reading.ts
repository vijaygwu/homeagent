// What the files of the invoice inbox's tab **From vendors** share that is
// neither drawn nor worded (docs/specs/m3-6-a-vendor-sends-an-invoice.md):
// the types of its readings and of its two commands' payloads, taken from
// the generated schema under short names; the choices of its list; its
// addresses, written here and nowhere else; the keys its readings are kept
// under; and the account a form opens with.
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";

type Schemas = components["schemas"];

// GET /api/vendor-submissions: the list.
export type Row = Schemas["VendorSubmissionOut"];
export type RowPage = Schemas["VendorSubmissionPage"];
export type Status = Row["status"];

// GET /api/vendor-submissions/{submission_id}: one of them.
export type Detail = Schemas["VendorSubmissionDetailOut"];
export type Bill = Schemas["VendorSubmissionBillOut"];

// GET /api/bill-options: the choices of the form that records a bill.
export type Options = Schemas["BillOptionsOut"];
export type AssociationOption = Schemas["BillOptionAssociationOut"];

// The two commands' payloads.
export type RecordPayload = Schemas["RecordVendorInvoicePayload"];
export type ReturnPayload = Schemas["ReturnVendorSubmissionPayload"];

type Role = StaffUser["role"];

// The roles the server lets record a bill and return an invoice. The server
// decides; this only chooses whether a button is drawn.
const MAY_ACT: readonly Role[] = ["admin", "manager", "accountant"];

/** The person who is offered the page's buttons, or null: for the
 * read-only role, and where the page is drawn with nobody signed in. */
export function actingUser(user: StaffUser | null): StaffUser | null {
  return user !== null && MAY_ACT.includes(user.role) ? user : null;
}

/** Whether a bill can be recorded of it: one that waits, and one that was
 * returned and that the vendor has not sent again with the same number. */
export function canRecord(submission: Detail): boolean {
  return (
    submission.status === "waiting" ||
    (submission.status === "returned" && submission.sent_again_as === null)
  );
}

/** The server's limit, so that a reason that cannot be stored is not
 * typed. */
export const MAX_REASON_LENGTH = 500;

/** How many the list asks for at a time. */
export const PAGE_SIZE = 50;

/**
 * What the list is filtered by. With no `?status=` the page shows those
 * that wait; `all` shows every one, and is asked with no status. Each other
 * is a status, sent as stored.
 */
export type Filter = Status | "all";

/** The choices, in the order the page offers them. */
export const FILTERS: readonly Filter[] = [
  "waiting",
  "recorded",
  "returned",
  "all",
];

/** The choice an address holds. A value that is no choice is ignored, and
 * `waiting`, which is what the page shows with no status, is none. */
export function filterOf(value: string | null): Filter {
  return FILTERS.find((filter) => filter === value) ?? "waiting";
}

/** The address of the list: the inbox's second tab. */
export const FROM_VENDORS = "/invoices/from-vendors";

/**
 * The own address of an invoice a vendor sent, beside the list, and the
 * list's own where none is named. `search` is what stands after the
 * question mark, without it: the list's choice, which an open one keeps.
 */
export function submissionAddress(
  submissionId: string | null | undefined,
  search = "",
): string {
  const path =
    submissionId === null || submissionId === undefined
      ? FROM_VENDORS
      : `${FROM_VENDORS}/${submissionId}`;
  return search === "" ? path : `${path}?${search}`;
}

/** The key every page of the list is kept under, whatever its choice. */
export const LIST_KEY = ["vendor-submissions"] as const;

/** The key one reading is kept under. */
export function submissionKey(submissionId: string, on: string): string[] {
  return ["vendor-submission", submissionId, on];
}

/**
 * The account of the vendor's trade in an association, with its fund: the
 * one whose code the submission's reading gave. Empty texts where the
 * association has no such account, no code was given or no association is
 * chosen.
 */
export function accountOfTrade(
  association: AssociationOption | undefined,
  code: string | null,
): { fundCode: string; accountId: string } {
  for (const fund of association?.funds ?? []) {
    const account = fund.accounts.find((one) => one.code === code);
    if (account !== undefined) {
      return { fundCode: fund.code, accountId: account.id };
    }
  }
  return { fundCode: "", accountId: "" };
}
