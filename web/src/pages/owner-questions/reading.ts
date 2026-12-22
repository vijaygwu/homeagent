// What the files of the Owner questions page share that is neither drawn
// nor worded (docs/specs/m4-3-homeowner-assistant.md, "What the staff see"
// and "Endpoints"): the types of its two readings and of its three
// commands' payloads, taken from the generated schema under short names; the choices
// of its list; its two addresses, written here and nowhere else; and the
// keys its readings are kept under.
import type { StaffUser } from "../../api/client";
import type { components } from "../../api/schema";
import type { Sent } from "../owner-emails/calls";

type Schemas = components["schemas"];

// GET /api/owner-questions: the list.
export type Row = Schemas["OwnerQuestionOut"];
export type RowPage = Schemas["OwnerQuestionPage"];
export type Status = Row["status"];

// GET /api/owner-questions/{question_id}: one question, with what a person
// did with it.
export type Detail = Schemas["OwnerQuestionDetailOut"];
export type Handling = Schemas["OwnerQuestionHandlingOut"];

// The three commands' payloads.
export type ReplyPayload = Schemas["ReplyToOwnerQuestionPayload"];
export type ClosePayload = Schemas["CloseOwnerQuestionPayload"];

export type PostPayload = Schemas["PostAssistantAnswerPayload"];

/** An answer that waits for a person. */
export type Draft = NonNullable<Detail["draft"]>;

/** What a person's call would do, and the call: a reply, a closing, the
 * posting of an answer, by an approval or by a post of their own, or the
 * rejection of a draft. */
export type Act = {
  kind: "replied" | "closed" | "posted" | "rejected";
  send: () => Promise<Sent<unknown>>;
};

/** Whether no person has handled a question yet, so that one may still
 * reply to it: also to one the assistant's answer settled. */
export function notHandled(status: Status): boolean {
  return status !== "replied" && status !== "closed";
}

/** Whether something of a question is left for a person, so that one may
 * close it. While a draft waits it is decided or replied past. */
export function mayClose(status: Status): boolean {
  return status === "new" || status === "needs_person";
}

type Role = StaffUser["role"];

// The roles the server lets reply to a question and close one. The server
// decides; this only chooses whether a button is drawn.
const MAY_ACT: readonly Role[] = ["admin", "manager", "accountant"];

/** The person who is offered the page's buttons, or null: for the
 * read-only role, and where the page is drawn with nobody signed in. */
export function actingUser(user: StaffUser | null): StaffUser | null {
  return user !== null && MAY_ACT.includes(user.role) ? user : null;
}

/** The server's limit, so that a reply that cannot be stored is not typed. */
export const MAX_REPLY_LENGTH = 4_000;

/** How many questions the list asks for at a time. */
export const PAGE_SIZE = 50;

/** How many associations the choice asks for at a time, until it has all. */
export const ASSOCIATIONS_PAGE_SIZE = 200;

/**
 * What the list is filtered by. With no `?status=` the page shows the
 * questions that are not finished, and asks for them with `waiting`; `all`
 * shows every question, and is asked with no status. The others are the
 * statuses, each sent as stored.
 */
export type Filter = "waiting" | Status | "all";

/** The choices, in the order the page offers them. */
export const FILTERS: readonly Filter[] = [
  "waiting",
  "new",
  "to_approve",
  "needs_person",
  "answered",
  "replied",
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

/** What the list is asked with for a choice: nothing for every question. */
export function statusAsked(
  filter: Filter,
): Exclude<Filter, "all"> | undefined {
  return filter === "all" ? undefined : filter;
}

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** The association an address holds, or nothing for all of them. A value
 * that is no id is ignored: the server would refuse the whole list. */
export function associationOf(value: string | null): string | undefined {
  return value !== null && UUID.test(value) ? value : undefined;
}

/** The address of the list. */
export const OWNER_QUESTIONS = "/owner-questions";

/**
 * A question's own address, beside the list, and the list's own where no
 * question is named. `search` is what stands after the question mark,
 * without it: the list's choices, which an open question keeps.
 */
export function ownerQuestionAddress(
  questionId: string | null | undefined,
  search = "",
): string {
  const path =
    questionId === null || questionId === undefined
      ? OWNER_QUESTIONS
      : `${OWNER_QUESTIONS}/${questionId}`;
  return search === "" ? path : `${path}?${search}`;
}

/** The key every page of the list is kept under, whatever its choices. */
export const LIST_KEY = ["owner-questions"] as const;

/** The key the choice of associations is kept under. */
export const ASSOCIATIONS_KEY = ["owner-question-associations"] as const;

/** The key one question's reading is kept under. */
export function questionKey(questionId: string): string[] {
  return ["owner-question", questionId];
}
