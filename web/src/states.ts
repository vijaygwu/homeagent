// One name and one colour for each state: the one table
// (docs/specs/u3-one-set-of-words.md). A page asks this file for a state's
// words and for its class and writes neither.
//
// The colour says who must act:
//   amber  a person must act. Nothing a person has already decided is amber.
//   blue   nothing is for a person yet: an agent or the system is at work,
//          or the thing is new or in progress.
//   green  done, or in good order.
//   grey   neutral: nothing to do. A proposal a person rejected is grey.
//   red    something went wrong: a call failed or was refused.
//
// Two states wait for a person, by name, on every page: "To decide", where
// an agent proposed and a person decides, and "Needs a person", where an
// agent could not go on. Both are amber.
//
// What is stored and what is sent do not change: every key below is the
// value the server stores or sends, and a filter sends it as it is.
import type { components } from "./api/schema";

export type Colour = "amber" | "blue" | "green" | "grey" | "red";
export type State = { text: string; colour: Colour };

type Schemas = components["schemas"];
type RunStep = Schemas["RunStepOut"]["state"];

const TO_DECIDE: State = { text: "To decide", colour: "amber" };
const NEEDS_A_PERSON: State = { text: "Needs a person", colour: "amber" };

/** A bill, on Bills and on a vendor's page. */
export const BILL: Record<Schemas["BillOut"]["status"], State> = {
  open: { text: "To approve", colour: "amber" },
  approved: { text: "To pay", colour: "amber" },
  paid: { text: "Paid", colour: "green" },
};

/**
 * The bills that are open or approved, and the dollars of them: a figure
 * and a choice of Status on Bills, a column on Vendors, a figure and a
 * column on a vendor's page. It is no state of one thing and has no pill.
 */
export const UNPAID = "Unpaid";

/**
 * The emails and the questionnaires that are not finished: those that are
 * new, to decide or in need of a person. It is the first choice of Status
 * in the invoice inbox and on the lender questionnaires, which open on it.
 * Like "Unpaid" it is no state of one thing and has no pill.
 */
export const NOT_FINISHED = "Not finished";

/** An invoice email, in the inbox and on the Agents page. */
export const EMAIL: Record<Schemas["InvoiceEmailOut"]["status"], State> = {
  new: { text: "New", colour: "blue" },
  proposed: TO_DECIDE,
  needs_person: NEEDS_A_PERSON,
  approved: { text: "Approved", colour: "green" },
  rejected: { text: "Rejected", colour: "grey" },
};

/** A lender questionnaire, on its page and on the Agents page. */
export const QUESTIONNAIRE: Record<
  Schemas["QuestionnaireItemOut"]["status"],
  State
> = {
  new: { text: "New", colour: "blue" },
  drafted: TO_DECIDE,
  needs_person: NEEDS_A_PERSON,
  finalized: { text: "Finalized", colour: "green" },
};

/** The label of an answer to a lender's question. */
export const ANSWER_LABEL: Record<Schemas["DraftAnswerOut"]["label"], State> = {
  supported: { text: "Supported", colour: "green" },
  needs_confirmation: { text: "Needs confirmation", colour: "amber" },
  not_found: { text: "Not found", colour: "grey" },
};

/** A source of an answer that a person must change before finalizing. */
export const ANSWER_SOURCE: Record<"replaced" | "changed", State> = {
  replaced: { text: "Source replaced", colour: "amber" },
  changed: { text: "Changed since the draft", colour: "amber" },
};

/** A drafted report, on its page and on the Agents page. */
export const REPORT: Record<
  "pending" | "approved" | "rejected" | "needs_person",
  State
> = {
  pending: TO_DECIDE,
  approved: { text: "Made as drafted", colour: "green" },
  rejected: { text: "Not used", colour: "grey" },
  needs_person: NEEDS_A_PERSON,
};

/** A preparation of a close. One that is out of date a person must reject. */
export const PREPARATION: Record<
  Schemas["ClosePreparationOut"]["state"],
  State
> = {
  waiting: TO_DECIDE,
  changed: { text: "Out of date", colour: "amber" },
  closed: { text: "Closed", colour: "green" },
  not_used: { text: "Not used", colour: "grey" },
  needs_person: NEEDS_A_PERSON,
};

/** A step of a preparation of a close: where its proposal stands. */
export const CLOSE_STEP: Record<Schemas["CloseStepOut"]["status"], State> = {
  pending: TO_DECIDE,
  approved: { text: "Approved", colour: "green" },
  rejected: { text: "Rejected", colour: "grey" },
};

/** A condition of a close. */
export const CLOSE_CONDITION: Record<"holds" | "stops", State> = {
  holds: { text: "Holds", colour: "green" },
  stops: { text: "Stops the close", colour: "amber" },
};

/**
 * A step of a run: its word for a screen reader, and the colour of the tint
 * its result stands on. A step is no pill. The server sends three states;
 * the fourth, `rejected`, is a step that proposes and was sent as `flagged`:
 * a person turned its proposal down, and nothing went wrong.
 */
export type RunStepState = RunStep | "rejected";
export const RUN_STEP: Record<RunStepState, State> = {
  done: { text: "Done", colour: "green" },
  waiting: TO_DECIDE,
  flagged: NEEDS_A_PERSON,
  rejected: { text: "Rejected", colour: "grey" },
};

/** A month of the books. */
export const MONTH: Record<Schemas["PeriodOut"]["status"], State> = {
  open: { text: "Open", colour: "blue" },
  closed: { text: "Closed", colour: "green" },
};

/**
 * The reconciliation of a bank statement. Two of its states wait for a
 * person, and Work lists a statement in one of them: with no reconciliation
 * at all, and with one whose figures are no longer the books'. The third,
 * a reconciliation that stands, is shown on the Bank page: the server says
 * of a reconciliation whether it is `current`.
 */
export const RECONCILIATION: Record<"none" | "stale" | "current", State> = {
  none: { text: "Not reconciled", colour: "amber" },
  stale: { text: "Needs reconciling again", colour: "amber" },
  current: { text: "Reconciled", colour: "green" },
};

/** The books of an association, in the list and in the header. */
export const BOOKS: Record<
  "no_books" | "no_month_closed" | "no_month_open",
  State
> = {
  no_books: { text: "No books yet", colour: "grey" },
  no_month_closed: { text: "No month closed", colour: "grey" },
  no_month_open: { text: "No month open", colour: "grey" },
};

/** An owner's access to the portal. A sentence that begins "Invited" is no
 * state of this table and has no pill. */
export const OWNER_ACCESS: Record<"active" | "disabled" | "none", State> = {
  active: { text: "Active", colour: "green" },
  disabled: { text: "Disabled", colour: "grey" },
  none: { text: "No login", colour: "grey" },
};

/** A section of a document that an amendment replaced: nothing to do. */
export const SECTION: Record<"replaced", State> = {
  replaced: { text: "Replaced", colour: "grey" },
};

/** A vendor's Status, which a later piece takes away. */
export const VENDOR: Record<"active" | "inactive", State> = {
  active: { text: "Active", colour: "green" },
  inactive: { text: "Inactive", colour: "grey" },
};

/**
 * How a call ended, in the Audit log and in a run's trail. It is not the
 * state of a thing: an entry says what came of a call on the day it was
 * made, and not whether a proposal still waits. So an entry is never
 * "To decide".
 */
export const OUTCOME: Record<Schemas["AuditEntryOut"]["outcome"], State> = {
  executed: { text: "Done", colour: "grey" },
  proposed: { text: "Proposed", colour: "grey" },
  held_over_cap: { text: "Held: over the spend cap", colour: "grey" },
  blocked_off: { text: "Refused: turned off for agents", colour: "red" },
  denied_permission: { text: "Refused: not allowed", colour: "red" },
  rejected_invalid: { text: "Refused: not valid", colour: "red" },
  failed: { text: "Failed", colour: "red" },
};

/** The colours of the three counts of Today. Their words are counts with
 * their nouns, which that page writes. */
export const BOARD_COUNT: Record<Schemas["BoardItemOut"]["state"], Colour> = {
  waiting: "amber",
  clear: "green",
  no_books: "grey",
};

/** The colour of the kind of an association. Its words are the kind as it
 * came, in upper case by the style sheet. */
export const ASSOCIATION_KIND: Colour = "grey";

/** Every table of states that holds words, by a name for each. */
export const STATES = {
  bill: BILL,
  email: EMAIL,
  questionnaire: QUESTIONNAIRE,
  answerLabel: ANSWER_LABEL,
  answerSource: ANSWER_SOURCE,
  report: REPORT,
  preparation: PREPARATION,
  closeStep: CLOSE_STEP,
  closeCondition: CLOSE_CONDITION,
  runStep: RUN_STEP,
  month: MONTH,
  reconciliation: RECONCILIATION,
  books: BOOKS,
  ownerAccess: OWNER_ACCESS,
  section: SECTION,
  vendor: VENDOR,
  outcome: OUTCOME,
} as const;

/** The class of a pill of a colour: `pill amber`. */
export function pillOf(colour: Colour): string {
  return `pill ${colour}`;
}

/** The class of the pill a state stands in. */
export function pillClass(state: State): string {
  return pillOf(state.colour);
}

type RunKind = Schemas["AgentRunOut"]["kind"];

// What a run has come to is the state of the thing it worked on: an email,
// a questionnaire or a drafted report.
const RUN: Record<RunKind, Record<string, State>> = {
  invoice_coding: EMAIL,
  questionnaire_draft: QUESTIONNAIRE,
  board_report_draft: REPORT,
};

/**
 * A run's state, by its kind. A state the kind's table does not hold is
 * shown as it came, on the quiet pill.
 */
export function runState(kind: RunKind, outcome: string): State {
  const table = RUN[kind];
  const found = Object.hasOwn(table, outcome) ? table[outcome] : undefined;
  return found ?? { text: outcome, colour: "grey" };
}
