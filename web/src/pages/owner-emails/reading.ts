// What the files of the Owner emails page share that is neither drawn nor
// worded (docs/specs/m4-2-1-owner-emails.md, "Reading" and "The page"):
// the types of its four readings and of its three commands' payloads,
// taken from the generated schema under short names; the choices of its
// list; its two addresses, each written here and nowhere else; and the
// keys its readings are kept under.
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";

type Schemas = components["schemas"];

// 1. GET /api/owner-emails: the list.
export type Row = Schemas["OwnerEmailOut"];
export type RowPage = Schemas["OwnerEmailPage"];
export type Status = Row["status"];
/** Whose record a sender's address is on today, by the server's one rule.
 * It does not say who wrote an email. */
export type Sender = Schemas["SenderOut"];
export type SenderHome = Schemas["SenderHomeOut"];

// 2. GET /api/owner-emails/{email_id}: one email, with its reply and what
// finished it.
export type Detail = Schemas["OwnerEmailDetailOut"];
export type Reply = Schemas["OwnerReplyOut"];
export type ReplyPart = Schemas["ReplyPartOut"];
export type Handling = Schemas["OwnerEmailHandlingOut"];

// 3. GET /api/owner-emails/{email_id}/home-sheet: a home's six figures.
export type HomeSheet = Schemas["HomeSheetOut"];
export type HomeFigure = Schemas["HomeFigureOut"];

// 4. POST /api/owner-emails/{email_id}/letter: the letter the command
// would make. Its body is the command's payload without the email and the
// digest.
export type LetterBody = Schemas["OwnerReplyLetterIn"];
export type Letter = Schemas["OwnerReplyLetterOut"];

// The three commands' payloads.
export type ReceivePayload = Schemas["ReceiveOwnerEmailPayload"];
export type FinalizePayload = Schemas["FinalizeOwnerReplyPayload"];
export type SetAsidePayload = Schemas["SetOwnerEmailAsidePayload"];
export type PartPayload = Schemas["ReplyPartPayload"];
export type SourcePayload = PartPayload["sources"][number];
export type Reason = SetAsidePayload["reason"];

/** A section the documents' own search found. */
export type Hit = Schemas["DocumentHitOut"];

type Role = StaffUser["role"];

// The roles the server lets take an owner's email in, finalize a reply and
// set an email aside. The server decides; this only chooses whether a
// button is drawn.
const MAY_ACT: readonly Role[] = ["admin", "manager", "accountant"];

/** The person who is offered the page's buttons, or null: for the
 * read-only role, and where the page is drawn with nobody signed in. */
export function actingUser(user: StaffUser | null): StaffUser | null {
  return user !== null && MAY_ACT.includes(user.role) ? user : null;
}

// The server's limits, so that a text that cannot be stored is not typed.
export const MAX_FROM_LENGTH = 320;
export const MAX_SUBJECT_LENGTH = 500;
export const MAX_MESSAGE_LENGTH = 20_000;
export const MAX_PARTS = 12;
export const MAX_POINT_LENGTH = 200;
export const MAX_ANSWER_LENGTH = 4_000;
export const MAX_SOURCES = 5;
export const MAX_NOTE_LENGTH = 200;
/** The longest text the documents' search takes. */
export const MAX_QUERY_LENGTH = 200;

/** How many emails the list asks for at a time. */
export const PAGE_SIZE = 50;

/**
 * What the list is filtered by. With no `?status=` the page shows the
 * emails that are not finished, and asks for them with `waiting`; `all`
 * shows every email, and is asked with no status. The two others are a
 * finished email's two states, each sent as stored.
 */
export type Filter = "waiting" | "replied" | "set_aside" | "all";

/** The four choices, in the order the page offers them. */
export const FILTERS: readonly Filter[] = [
  "waiting",
  "replied",
  "set_aside",
  "all",
];

/** The choice an address holds. A value that is no choice is ignored:
 * `waiting` is what the page shows with no status, and is no value of the
 * address. */
export function filterOf(value: string | null): Filter {
  return (
    FILTERS.find((filter) => filter !== "waiting" && filter === value) ??
    "waiting"
  );
}

/** What the list is asked with for a choice: nothing for every email. */
export function statusAsked(
  filter: Filter,
): Exclude<Filter, "all"> | undefined {
  return filter === "all" ? undefined : filter;
}

/** The address of the list. */
export const OWNER_EMAILS = "/owner-emails";

/**
 * An owner's email's own address, beside the list, and the list's own
 * where no email is named. `search` is what stands after the question
 * mark, without it: the list's choice, which an open email keeps.
 */
export function ownerEmailAddress(
  emailId: string | null | undefined,
  search = "",
): string {
  const path =
    emailId === null || emailId === undefined
      ? OWNER_EMAILS
      : `${OWNER_EMAILS}/${emailId}`;
  return search === "" ? path : `${path}?${search}`;
}

/** The address of a section of a document of an association, on the
 * Documents page: the element the part after `#` names. */
export function sectionAddress(
  associationId: string,
  documentId: string,
  number: string,
): string {
  return `/associations/${associationId}/documents/${documentId}#s-${number}`;
}

/** The key every page of the list is kept under, whatever its choice. */
export const LIST_KEY = ["owner-emails"] as const;

/** The key one email's reading is kept under. */
export function emailKey(emailId: string): string[] {
  return ["owner-email", emailId];
}
