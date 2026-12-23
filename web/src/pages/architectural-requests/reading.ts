// What the files of the Architectural requests page share that is neither
// drawn nor worded (docs/specs/m2-3-architectural-requests.md, "What the
// staff see" and "Endpoints"): the types of its two readings and of its two
// commands' payloads, from the generated schema under short names; the
// choices of its list; its two addresses, written here and nowhere else;
// the values of the form and what of them is sent; and the keys its
// readings are kept under.
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";
import { clean } from "../owner-emails/words";

type Schemas = components["schemas"];

// GET /api/architectural-requests: the list. `silence_approves` says that
// the request waits and that its documents count a silence as an approval, and
// `silence_may_approve` the same of a meaning that is unconfirmed.
export type Row = Schemas["ArchitecturalOut"];
export type RowPage = Schemas["ArchitecturalPage"];
export type Status = Row["status"];

// GET /api/architectural-requests/{request_id}: one request, with
// everything recorded of it.
export type Detail = Schemas["ArchitecturalDetailOut"];
export type Decision = Schemas["ArchitecturalRecordOut"];
export type Outcome = Decision["outcome"];
export type DecidedBy = NonNullable<Decision["decided_by"]>;
export type Section = NonNullable<Decision["section"]>;

// What the Architectural request agent read of a request
// (docs/specs/m4-8-architectural-request-agent.md): quotations and codes,
// after the server's checks. For one that needs a person every part is null,
// empty or false.
export type ArchitecturalReading = Schemas["ArchitecturalReadingOut"];
export type ReadSource = Schemas["ArchitecturalSourceOut"];
export type Proposal = Schemas["ArchitecturalProposedDayOut"];
/** What a request can be without, and what a person looks for by hand. */
export type MayBeMissing = ArchitecturalReading["missing"][number];
export type ByHand = ArchitecturalReading["by_hand"][number];

// GET /api/associations/{association_id}/document-search: one result.
export type Hit = Schemas["DocumentHitOut"];

// The two commands' payloads.
export type DayPayload = Schemas["RecordArchitecturalDecideByDayPayload"];
export type DecisionPayload = Schemas["DecideArchitecturalRequestPayload"];

type Role = StaffUser["role"];

// The roles the server lets record a day and a decision. The server
// decides; this only chooses whether a button is drawn.
const MAY_ACT: readonly Role[] = ["admin", "manager"];

/** The person who is offered the page's buttons, or null: for the other
 * two roles, and where the page is drawn with nobody signed in. */
export function actingUser(user: StaffUser | null): StaffUser | null {
  return user !== null && MAY_ACT.includes(user.role) ? user : null;
}

/** The server's limits, so that a text that cannot be stored or asked for
 * is not typed. */
export const MAX_TEXT_LENGTH = 2_000;
export const MAX_QUERY_LENGTH = 200;

/** What the documents are searched for when a request is opened. */
export const FIRST_SEARCH = "architectural";

// --- The form ----------------------------------------------------------------

/** The answers to "What was decided?" that name who decided, the day and a
 * section. */
export function isDecision(outcome: Outcome): boolean {
  return (
    outcome === "approved" ||
    outcome === "approved_with_conditions" ||
    outcome === "denied"
  );
}

/** The answers that hold no text. */
export function hasText(outcome: Outcome): boolean {
  return outcome !== "approved" && outcome !== "not_decided";
}

/** What a person has filled in, kept while the form is open whatever is
 * chosen: an empty text is a field nobody has filled. */
export type Values = {
  outcome: Outcome | "";
  decidedBy: DecidedBy | "";
  decidedOn: string;
  section: Hit | null;
  text: string;
};

export const NOTHING_FILLED: Values = {
  outcome: "",
  decidedBy: "",
  decidedOn: "",
  section: null,
  text: "",
};

/** What is sent of a filled form, with null for each field that does not go
 * with its answer; or null while a field that goes with it is empty. The
 * record it takes the place of is the one the person was shown. */
export function payloadOf(
  request: Detail,
  values: Values,
): DecisionPayload | null {
  const { outcome, decidedBy, decidedOn, section } = values;
  if (outcome === "") {
    return null;
  }
  const text = hasText(outcome) ? clean(values.text) : null;
  if (text === "") {
    return null;
  }
  const same = {
    request_id: request.id,
    replaces_id: request.standing_id,
    outcome,
    text,
  };
  if (!isDecision(outcome)) {
    return {
      ...same,
      decided_by: null,
      decided_on: null,
      document_id: null,
      section_number: null,
    };
  }
  if (decidedBy === "" || decidedOn === "" || section === null) {
    return null;
  }
  return {
    ...same,
    decided_by: decidedBy,
    decided_on: decidedOn,
    document_id: section.document_id,
    section_number: section.number,
  };
}

/** The record that stands, or null where nothing was recorded. */
export function standingOf(request: Detail): Decision | null {
  return (
    request.records.find((record) => record.id === request.standing_id) ?? null
  );
}

/** Whether what a form records corrects a decision the owner was shown: one
 * stands, and the request does not wait. */
export function isCorrection(request: Detail): boolean {
  return request.status !== "waiting";
}

// --- The reading ---------------------------------------------------------------

/** What the rules can ask for that a request names in words, in the order
 * a sentence has them. */
export const MAY_BE_MISSING: readonly MayBeMissing[] = ["colors", "materials"];

/** The proposed day that waits for a person, or null. */
export function waitingProposal(request: Detail): Proposal | null {
  const proposal = request.reading?.proposal ?? null;
  return proposal?.status === "pending" ? proposal : null;
}

/** Whether a request still needs a day to decide by: it waits, and nobody
 * recorded one. */
export function takesDay(request: Detail): boolean {
  return request.status === "waiting" && request.decide_by_record === null;
}

// --- The list ------------------------------------------------------------------

/** How many requests the list asks for at a time. */
export const PAGE_SIZE = 50;

/** How many associations the choice asks for at a time, until it has all. */
export const ASSOCIATIONS_PAGE_SIZE = 200;

/**
 * What the list is filtered by. With no `?status=` the page shows the
 * requests that are not finished, and asks for them with `waiting`; `all`
 * shows every request, and is asked with no status. The others are the
 * statuses, each sent as stored.
 */
export type Filter = Status | "all";

/** The choices, in the order the page offers them. */
export const FILTERS: readonly Filter[] = [
  "waiting",
  "approved",
  "approved_with_conditions",
  "denied",
  "more_information",
  "closed",
  "all",
];

/** The choice an address holds. A value that is no choice is ignored, and
 * `waiting`, which is what the page shows with no status, is none. */
export function filterOf(value: string | null): Filter {
  return (
    FILTERS.find((filter) => filter !== "waiting" && filter === value) ??
    "waiting"
  );
}

/** What the list is asked with for a choice: nothing for every request. */
export function statusAsked(filter: Filter): Status | undefined {
  return filter === "all" ? undefined : filter;
}

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** The association an address holds, or nothing for all of them. A value
 * that is no id is ignored: the server would refuse the whole list. */
export function associationOf(value: string | null): string | undefined {
  return value !== null && UUID.test(value) ? value : undefined;
}

/** The address of the list. */
export const ARCHITECTURAL_REQUESTS = "/architectural-requests";

/**
 * A request's own address, beside the list, and the list's own where no
 * request is named. `search` is what stands after the question mark,
 * without it: the list's choices, which an open request keeps.
 */
export function architecturalRequestAddress(
  requestId: string | null | undefined,
  search = "",
): string {
  const path =
    requestId === null || requestId === undefined
      ? ARCHITECTURAL_REQUESTS
      : `${ARCHITECTURAL_REQUESTS}/${requestId}`;
  return search === "" ? path : `${path}?${search}`;
}

/** The key every page of the list is kept under, whatever its choices. */
export const LIST_KEY = ["architectural-requests"] as const;

/** The key the choice of associations is kept under. */
export const ASSOCIATIONS_KEY = ["architectural-associations"] as const;

/** The key every request's reading is kept under, and one request's. */
export const REQUEST_KEY = "architectural-request";
export function requestKey(requestId: string): string[] {
  return [REQUEST_KEY, requestId];
}
