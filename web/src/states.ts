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
import { daysBetween } from "./dates";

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
 * A vendor's invoice, on the vendor's own page
 * (docs/specs/m3-5-a-vendors-own-view.md): a bill as its vendor reads it,
 * by the state the server sends. One that is received and one that is
 * approved ask nothing of the vendor who reads them, so both are blue; one
 * that is paid is done.
 */
export const VENDOR_INVOICE: Record<
  Schemas["VendorPortalInvoiceOut"]["status"],
  State
> = {
  received: { text: "Received", colour: "blue" },
  approved: { text: "Approved", colour: "blue" },
  paid: { text: "Paid", colour: "green" },
};

/**
 * A vendor's invoices that are received or approved: the first choice of
 * the vendor's own page, which opens on it. As "Unpaid" does for the staff
 * it stands for two states, is no state of one thing and has no pill.
 */
export const NOT_PAID = "Not paid";

/**
 * The emails and the questionnaires that are not finished: those that are
 * new, to decide or in need of a person. It is the first choice of Status
 * in the invoice inbox and on the lender questionnaires, which open on it.
 * Like "Unpaid" it is no state of one thing and has no pill. The
 * photographs of a round that are not finished, those that need a person,
 * have a finding proposed or were not read, are the first choice of that
 * list's filter under the same words
 * (docs/specs/m4-7-2-photograph-reading.md). And the owners' emails that
 * are not finished, those to answer, to decide or in need of a person, are
 * the first choice of their list (docs/specs/m4-2-1-owner-emails.md,
 * docs/specs/m4-2-2-owner-reply-agent.md). So are the invoices vendors sent
 * that wait to be recorded (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
 */
export const NOT_FINISHED = "Not finished";

/**
 * What became of an agent's proposals, on its card of the Agents page
 * (docs/specs/n1-names-and-records.md): the label of each count, by the
 * count's name. The last two count a part of what the fifth counts. They
 * are the words of a count and no state of one thing: none has a pill.
 * "To decide" is the table's own.
 */
export const AGENT_RECORD: Record<
  | "waiting"
  | "as_proposed"
  | "changed"
  | "rejected"
  | "needs_person"
  | "then_by_hand"
  | "then_set_aside",
  string
> = {
  waiting: TO_DECIDE.text,
  as_proposed: "Carried out as proposed",
  changed: "Carried out after a change",
  rejected: "Rejected",
  needs_person: "Stopped: a person was needed",
  then_by_hand: "Then recorded by hand",
  then_set_aside: "Then set aside",
};

/**
 * The Owner reply agent's card of the Agents page
 * (docs/specs/m4-2-2-owner-reply-agent.md): the one label of its own. Its
 * six other counts read by the words every card has, `AGENT_RECORD`'s;
 * the sixth of that table speaks of a bill, and on this card the count is
 * of the emails a person then replied to. It is the word of a count and
 * no state of one thing: it has no pill.
 */
export const OWNER_REPLY_RECORD: Record<"then_by_hand", string> = {
  then_by_hand: "Then replied to by hand",
};

/**
 * The Homeowner assistant's card of the Agents page
 * (docs/specs/m4-3-homeowner-assistant.md): the two labels of its own. Its
 * four other counts read by the words every card has, `AGENT_RECORD`'s. They
 * are the words of a count and no state of one thing: none has a pill.
 */
export const ASSISTANT_RECORD: Record<"posted_alone" | "person_asked", string> =
  {
    posted_alone: "Posted with no person between",
    person_asked: "Its owner then asked for a person",
  };

/** What each step of a question the Homeowner assistant read is called, in
 * a run of the Agents page: plain words with no pill. */
export const ASSISTANT_TASK: Record<
  "find_answer" | "leave_to_person" | "propose_answer" | "post_answer",
  string
> = {
  find_answer: "Find what answers it",
  leave_to_person: "Leave the rest to a person",
  propose_answer: "Propose the answer",
  post_answer: "Post the answer",
};

/**
 * The Architectural request agent's card of the Agents page
 * (docs/specs/m4-8-architectural-request-agent.md): the two labels of its
 * own. What became of the days it proposed reads by the words every card
 * has, `AGENT_RECORD`'s. They are the words of a count and no state of one
 * thing: none has a pill.
 */
export const ARCHITECTURAL_RECORD: Record<"read" | "days", string> = {
  read: "Requests read",
  days: "Days proposed",
};

/** What each step of a request that agent read is called, in a run of the
 * Agents page, after its own `read_documents`: plain words with no pill. */
export const ARCHITECTURAL_TASK: Record<
  "read_request" | "leave_out" | "work_out_day" | "propose_day",
  string
> = {
  read_request: "Find what the documents say",
  leave_out: "Leave out what failed a check",
  work_out_day: "Work out the day to decide by",
  propose_day: "Propose the day",
};

/** A staff member's role in words, on the Staff page, by the role as
 * stored. Plain words with no pill. */
export const STAFF_ROLE: Record<Schemas["StaffMemberOut"]["role"], string> = {
  admin: "Admin",
  manager: "Manager",
  accountant: "Accountant",
  read_only: "Read only",
};

/** What stands in the place of the name of a staff member who has none, on
 * the Staff page. Plain words with no pill. */
export const NO_NAME = "No name set";

/**
 * An invoice email, in the inbox and on the Agents page. The last two are
 * what a person did with an email
 * (docs/specs/i2-a-next-step-in-the-inbox.md): green where the bill is in
 * the books, and grey where a person decided and nothing went wrong.
 */
export const EMAIL: Record<Schemas["InvoiceEmailOut"]["status"], State> = {
  new: { text: "New", colour: "blue" },
  proposed: TO_DECIDE,
  needs_person: NEEDS_A_PERSON,
  approved: { text: "Approved", colour: "green" },
  rejected: { text: "Rejected", colour: "grey" },
  recorded_by_hand: { text: "Recorded by hand", colour: "green" },
  set_aside: { text: "Set aside", colour: "grey" },
};

/**
 * The second mark of an invoice email that was picked for a check
 * (docs/specs/a1-agent-track-record.md): a person enters its bill before
 * seeing what the agent wrote. It stands beside "To decide", which the email
 * keeps.
 */
export const INVOICE_CHECK: Record<"to_check", State> = {
  to_check: { text: "To check", colour: "amber" },
};

/** A field in which a check and the agent can differ. */
export type CheckField = Schemas["InvoiceCheckOut"]["differs"][number];

/** What each such field is called, in the order the server gives them.
 * Plain words with no pill. */
export const CHECK_FIELD: Record<CheckField, string> = {
  association: "Association",
  vendor: "Vendor",
  invoice_number: "Invoice number",
  invoice_date: "Invoice date",
  amount: "Amount",
  account: "Account",
  not_a_bill: "Not a bill",
};

/**
 * An owner's email, on its page (docs/specs/m4-2-1-owner-emails.md). One
 * that is new waits for a person, who answers it or sets it aside; one a
 * person replied to is done; one a person set aside is decided, and
 * nothing went wrong. Between them stand the two states the Owner reply
 * agent gives an email (docs/specs/m4-2-2-owner-reply-agent.md): one whose
 * drafted reply waits for a person, and one the agent could not draft or
 * whose draft was not used, each by the table's own words.
 */
export const OWNER_EMAIL: Record<Schemas["OwnerEmailOut"]["status"], State> = {
  new: { text: "To answer", colour: "amber" },
  drafted: TO_DECIDE,
  needs_person: NEEDS_A_PERSON,
  replied: { text: "Replied", colour: "green" },
  set_aside: { text: "Set aside", colour: "grey" },
};

/**
 * A question an owner asked in the portal, on the staff's page
 * (docs/specs/m4-3-homeowner-assistant.md). One that is new, one whose
 * drafted answer waits and one that needs a person each wait for a person;
 * one the assistant's answer settled and one a person replied to are done;
 * one closed without a reply is decided, and nothing went wrong.
 */
export const OWNER_QUESTION: Record<
  Schemas["OwnerQuestionOut"]["status"],
  State
> = {
  new: { text: "To answer", colour: "amber" },
  to_approve: TO_DECIDE,
  needs_person: NEEDS_A_PERSON,
  answered: { text: "Answered", colour: "green" },
  replied: { text: "Replied", colour: "green" },
  closed: { text: "Closed", colour: "grey" },
};

/**
 * An invoice a vendor sent from its portal, on the staff's page
 * (docs/specs/m3-6-a-vendor-sends-an-invoice.md). One that waits a person
 * records as a bill or returns; one with a bill is done; one a person
 * returned is decided, and nothing went wrong.
 */
export const VENDOR_SUBMISSION: Record<
  Schemas["VendorSubmissionOut"]["status"],
  State
> = {
  waiting: { text: "To record", colour: "amber" },
  recorded: { text: "Recorded", colour: "green" },
  returned: { text: "Returned", colour: "grey" },
};

/**
 * The same invoice on the vendor's own page, while it is no bill
 * (docs/specs/m3-6-a-vendor-sends-an-invoice.md). One that was sent asks
 * nothing of the vendor who reads it; one that was returned the vendor
 * corrects and sends again. One the staff recorded is a bill, stands among
 * the vendor's invoices and has no state here.
 */
export const VENDOR_SENT: Record<
  Exclude<Schemas["VendorPortalSubmissionOut"]["state"], "recorded">,
  State
> = {
  sent: { text: "Sent", colour: "blue" },
  returned: { text: "Returned", colour: "amber" },
};

/**
 * A question an owner asked, on the owner's own home page
 * (docs/specs/m2-3-architectural-requests.md). While it is looked at and
 * while the staff have it, nothing is asked of the owner who reads it.
 */
export const OWN_QUESTION: Record<
  Schemas["PortalQuestionOut"]["state"],
  State
> = {
  looking: { text: "Looking for an answer", colour: "blue" },
  with_staff: { text: "With the staff", colour: "blue" },
  answered: { text: "Answered", colour: "green" },
  closed: { text: "Closed", colour: "grey" },
};

/**
 * A request to change the outside of a home, on the owner's own pages
 * (docs/specs/m2-3-architectural-requests.md). One for which more
 * information is needed waits for the owner who reads it, and for nobody
 * else. A denial is decided, and nothing went wrong.
 */
export const OWN_CHANGE: Record<
  Schemas["PortalArchitecturalOut"]["state"],
  State
> = {
  waiting: { text: "With the staff", colour: "blue" },
  approved: { text: "Approved", colour: "green" },
  approved_with_conditions: {
    text: "Approved with conditions",
    colour: "green",
  },
  denied: { text: "Denied", colour: "grey" },
  more_information: { text: "More information needed", colour: "amber" },
  closed: { text: "Closed", colour: "grey" },
};

/**
 * The same request on the staff's page. One that waits needs a person to
 * record what was decided, and one for which more information was asked
 * waits for its owner.
 */
export const ARCHITECTURAL_REQUEST: Record<
  Schemas["ArchitecturalOut"]["status"],
  State
> = {
  waiting: { text: "Decision needed", colour: "amber" },
  approved: { text: "Approved", colour: "green" },
  approved_with_conditions: {
    text: "Approved with conditions",
    colour: "green",
  },
  denied: { text: "Denied", colour: "grey" },
  more_information: { text: "More information asked for", colour: "blue" },
  closed: { text: "Closed", colour: "grey" },
};

/** What the documents of a request that waits say of silence, beside its
 * status in the staff's list
 * (docs/specs/m4-8-architectural-request-agent.md): nobody need decide for it
 * to count as approved, so a person must act. The second stands in the place
 * of the first where the server could not confirm what was read. */
export const SILENCE_APPROVES: Record<"approves" | "may_approve", State> = {
  approves: { text: "Silence approves", colour: "amber" },
  may_approve: { text: "Silence may approve: unconfirmed", colour: "amber" },
};

/** A meaning of silence the server's strict rule cannot confirm, beside its
 * sentence on the open request: a person reads it. */
export const SILENCE_MEANING: Record<"unconfirmed", State> = {
  unconfirmed: { text: "Unconfirmed: read the sentence", colour: "amber" },
};

/** What the Architectural request agent's reading of a request has come to,
 * on the Agents page: that a person is needed, that it was read and no day
 * was proposed, or what became of the proposed day. */
export const ARCHITECTURAL_READING: Record<
  "needs_person" | "read" | "pending" | "approved" | "rejected",
  State
> = {
  needs_person: NEEDS_A_PERSON,
  read: { text: "Read", colour: "green" },
  pending: TO_DECIDE,
  approved: { text: "Approved", colour: "green" },
  rejected: { text: "Rejected", colour: "grey" },
};

/** What became of a request to read an association's documents
 * (docs/specs/m5-1-association-onboarding.md): a person is needed where they
 * were not read, one decides while a group of rules waits, and after that
 * they are read. What became of each group is a step of the run. */
export const SHEET_READING: Record<"needs_person" | "pending" | "read", State> =
  {
    needs_person: NEEDS_A_PERSON,
    pending: TO_DECIDE,
    read: { text: "Read", colour: "green" },
  };

/** The Onboarding agent's card of the Agents page: the words of the two
 * counts that are its own, and no state of one thing. */
export const SHEET_RECORD: Record<"read" | "groups", string> = {
  read: "Requests read",
  groups: "Groups of rules proposed",
};

/** What each step of that agent's run is called, after its own
 * `read_documents`: plain words with no pill. */
export const SHEET_TASK: Record<
  Extract<
    Schemas["RunStepOut"]["task"],
    "find_rules" | "drop_entries" | "propose_rules"
  >,
  string
> = {
  find_rules: "Find the rules",
  drop_entries: "Leave out what failed a check",
  propose_rules: "Propose a group of rules",
};

/** The kinds of change a request asks for, in the order the form offers
 * them, as the owner and the staff both read them: plain words with no
 * pill, by the kind as stored. */
export const CHANGE_KIND: Record<
  Schemas["PortalArchitecturalOut"]["kind"],
  string
> = {
  paint: "Paint or color",
  fence: "Fence or gate",
  roof: "Roof",
  solar: "Solar",
  landscaping: "Trees and planting",
  addition: "Addition or structure",
  other: "Something else",
};

/** Why an owner's email was set aside, as the form offers the five and as
 * a finished email reads: plain words with no pill, by the reason as
 * stored. */
export const OWNER_EMAIL_REASON: Record<
  Schemas["SetOwnerEmailAsidePayload"]["reason"],
  string
> = {
  no_reply_needed: "No reply needed",
  not_for_us: "Not for us",
  answered_another_way: "Answered another way",
  duplicate: "A duplicate",
  other: "Other",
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

/** A vendor that is not active, on the list and on a vendor's page. One
 * that is active has no pill: its standing says what there is to say. */
export const VENDOR: Record<"inactive", State> = {
  inactive: { text: "Inactive", colour: "grey" },
};

type Standing = Schemas["VendorStandingOut"];

/**
 * A vendor's standing, where its words are fixed
 * (docs/specs/v2-vendor-records.md): on the list of the vendors, on a
 * vendor's page and on a bill's row. A person must act, so each is amber.
 * The two standings that expire soon carry the server's number of days
 * and stand in no table: `standingState` gives them. The two of the
 * insurance a vendor must carry are docs/specs/v3-insurance-required.md's.
 */
export const VENDOR_STANDING: Record<
  Extract<
    Standing["state"],
    | "no_tax_form"
    | "insurance_missing"
    | "insurance_expired"
    | "license_expired"
    | "insurance_below"
  >,
  State
> = {
  no_tax_form: { text: "No tax form on file", colour: "amber" },
  insurance_missing: {
    text: "No liability insurance on file",
    colour: "amber",
  },
  insurance_expired: { text: "Insurance expired", colour: "amber" },
  license_expired: { text: "License expired", colour: "amber" },
  insurance_below: {
    text: "Insurance below what is required",
    colour: "amber",
  },
};

/** A vendor in good standing: plain words on a vendor's page, and nothing
 * on the list and on a bill's row. It is no state that waits and has no
 * pill. */
export const IN_GOOD_STANDING = "In good standing";

/** A certificate or a license of a vendor that has run out. One that
 * expires soon carries the server's number of days: `recordState` gives
 * it. */
export const VENDOR_RECORD: Record<"expired", State> = {
  expired: { text: "Expired", colour: "amber" },
};

/** The states of a certificate, a license and a tax form that ask nothing
 * of a person: plain words with no pill. */
export const VENDOR_RECORD_WORDS: Record<
  "in_force" | "replaced" | "on_file",
  string
> = {
  in_force: "In force",
  replaced: "Replaced",
  on_file: "On file",
};

/**
 * The words of who checked and what was sent
 * (docs/specs/r1-who-checked-and-what-was-sent.md) that are no state of
 * the table: plain words with no pill. None is a kind of work and none
 * says that a person must act: a reconciliation with no review blocks
 * nothing, and "Not given", "Not ratified" and "Not sent" say only that
 * nobody recorded it here. "Earlier record" stands at the head of a quiet
 * line, for a row that a later one has put right.
 */
export const SIGNOFF_WORDS: Record<
  "not_reviewed" | "not_given" | "not_ratified" | "not_sent" | "earlier",
  string
> = {
  not_reviewed: "Not reviewed",
  not_given: "Not given",
  not_ratified: "Not ratified",
  not_sent: "Not sent",
  earlier: "Earlier record",
};

/** How a packet was given to the board, as a record of it reads. */
export const GIVEN_HOW: Record<Schemas["PacketDeliveryOut"]["method"], string> =
  {
    email: "By email",
    meeting: "At a meeting",
    portal: "Through the portal",
    paper: "On paper",
  };

/** How an answer sheet was sent to the lender, as a record of it reads. */
export const SENT_HOW: Record<
  Schemas["AnswerSheetDeliveryOut"]["method"],
  string
> = {
  email: "By email",
  lender_portal: "Through the lender's portal",
  fax: "By fax",
  mail: "By mail",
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

/**
 * A thing that waits past the day it is due by
 * (docs/specs/w1-when-it-is-due.md): a bill that waits past its due day,
 * a questionnaire that is not finished past its return-by day, an
 * architectural request that waits past its day to decide by, and on
 * Work a line of bills or a questionnaire's proposal past its day. A
 * person must act, so it is amber. It is a mark from the reader's own
 * day and no state of the books: `dueState` gives it. The word also
 * names the fourth figure of the Bills page.
 */
export const DUE: Record<"overdue", State> = {
  overdue: { text: "Overdue", colour: "amber" },
};

/** The colour of the kind of an association. Its words are the kind as it
 * came, in upper case by the style sheet. */
export const ASSOCIATION_KIND: Colour = "grey";

// --- Inspections (docs/specs/m4-7-1-inspections.md) --------------------------

type RuleKind = Schemas["InspectionRuleOut"]["kind"];

/**
 * The six kinds of rule an inspection holds a home to, in the order every
 * list of the kinds has (docs/specs/m4-7-3-three-more-kinds.md added the
 * last three): the name a page shows for each, and the product's words
 * under it. The words say what a kind is about and state no rule: the rule
 * is the section a rule line cites. They are no states and have no pill.
 */
export const RULE_KIND: Record<RuleKind, { name: string; words: string }> = {
  lawn: {
    name: "Lawn",
    words: "The lawn and the planting of a home, where the owner keeps them.",
  },
  trash_containers: {
    name: "Trash containers",
    words:
      "Trash and recycling containers, bags and bulky items, and when they may be out.",
  },
  vehicles: {
    name: "Vehicles",
    words: "Where a vehicle may stand, and what may not be kept at a home.",
  },
  weeds: {
    name: "Weeds",
    words:
      "Weeds in the walk and the driveway of a home, where the owner keeps them.",
  },
  mildew: {
    name: "Mildew",
    words:
      "Mildew and stains on the outside walls of a home, where the owner keeps them.",
  },
  mailbox: {
    name: "Mailbox",
    words: "A home's mailbox and its post.",
  },
};

/**
 * A violation, in the list of an association's violations and on its own
 * pane. One with no notice waits for a person, who makes the notice; one
 * with a notice waits for the owner, so nothing is for a person yet.
 */
export const VIOLATION: Record<Schemas["ViolationItemOut"]["status"], State> = {
  to_notice: { text: "Needs a notice", colour: "amber" },
  noticed: { text: "Notice made", colour: "blue" },
  cured: { text: "Put right", colour: "green" },
  withdrawn: { text: "Withdrawn", colour: "grey" },
};

/**
 * A photograph of a round, in one of five states
 * (docs/specs/m4-7-2-photograph-reading.md). Two wait for a person: one
 * the agent or a taken-back finding handed over, and one on which a
 * proposed finding waits to be decided. "Nothing found" says that the
 * agent read it or a person looked and nothing stands on it; "Not read"
 * says only that nobody has looked yet: it is neutral, and no verdict on
 * the home.
 */
export const PHOTOGRAPH: Record<Schemas["RoundPhotographOut"]["state"], State> =
  {
    needs_person: NEEDS_A_PERSON,
    finding_proposed: { text: "Finding proposed", colour: "amber" },
    finding_recorded: { text: "Finding recorded", colour: "blue" },
    nothing_found: { text: "Nothing found", colour: "green" },
    not_read: { text: "Not read", colour: "grey" },
  };

/**
 * The Inspection agent's card of the Agents page
 * (docs/specs/m4-7-2-photograph-reading.md): the words of the five counts
 * that are its own. Under "Findings proposed" and under "Closings
 * proposed" stand what waits, what was approved and what was rejected, in
 * the words every card has for them, `AGENT_RECORD`'s. "Nothing found" is
 * the photograph's state's own, written once. They are the words of a
 * count and no state of one thing: none has a pill.
 */
export const INSPECTION_RECORD: Record<
  "read" | "nothing_found" | "needs_person" | "findings" | "closings",
  string
> = {
  read: "Photographs read",
  nothing_found: PHOTOGRAPH.nothing_found.text,
  needs_person: "Handed to a person",
  findings: "Findings proposed",
  closings: "Closings proposed",
};

/** What the two tasks of a photograph's reading are called in a run of
 * the Agents page, by the task's name. Plain words with no pill. */
export const READING_TASK: Record<
  Extract<Schemas["RunStepOut"]["task"], "read_photograph" | "propose_finding">,
  string
> = {
  read_photograph: "Read the photograph",
  propose_finding: "Propose a finding",
};

/** What the five tasks of a drafted reply to an owner's email are called
 * in a run of the Agents page (docs/specs/m4-2-2-owner-reply-agent.md), by
 * the task's name. The last is what a person then did with the email,
 * replied to it or set it aside: an email is finished by either. Plain
 * words with no pill. */
export const REPLY_TASK: Record<
  Extract<
    Schemas["RunStepOut"]["task"],
    | "read_documents"
    | "read_account"
    | "draft_reply"
    | "propose_reply"
    | "finalize_reply"
  >,
  string
> = {
  read_documents: "Read the documents",
  read_account: "Read the home's account",
  draft_reply: "Draft the reply",
  propose_reply: "Propose the reply",
  finalize_reply: "Finish the email",
};

const HANDED_TO_A_PERSON = "handed to a person.";

/**
 * What a page shows for the agent's reading of a photograph, after "Read
 * by the Inspection agent:", by how the reading ended. A reading that
 * found something has its proposals under it; one that handed the
 * photograph to a person has its stored reason under it, as text, and for
 * a number that is not the home's the digits it read. They are plain
 * words with no pill, and no page writes how a reading ended by its name.
 */
export const READING: Record<
  Schemas["PhotographReadingOut"]["disposition"],
  string
> = {
  read_nothing: "nothing found.",
  read_findings: "something found.",
  declined: HANDED_TO_A_PERSON,
  no_number: HANDED_TO_A_PERSON,
  wrong_number: HANDED_TO_A_PERSON,
  invalid_answer: HANDED_TO_A_PERSON,
  refused: HANDED_TO_A_PERSON,
  truncated: HANDED_TO_A_PERSON,
  unparsed: HANDED_TO_A_PERSON,
  too_large: HANDED_TO_A_PERSON,
  rejected_picture: HANDED_TO_A_PERSON,
  blocked: HANDED_TO_A_PERSON,
};

/** What a page writes before the digits a reading read. */
export const NUMBER_READ = "Number read:";

/** Whether a reading's page shows the digits it read: only where the
 * number, which is not the home's, is why the reading handed the
 * photograph to a person. A page asks here, and names no way a reading
 * ended. */
export function showsNumberRead(
  disposition: Schemas["PhotographReadingOut"]["disposition"],
): boolean {
  return disposition === "wrong_number";
}

/** Why a violation is closed, as the form that closes one offers the two:
 * plain words with no pill. Each is the word of the state the closing
 * leaves the violation in. */
export const CLOSE_REASON: Record<
  Schemas["CloseViolationPayload"]["reason"],
  string
> = {
  cured: VIOLATION.cured.text,
  withdrawn: VIOLATION.withdrawn.text,
};

/** A rule line that is not in force, on the card of its kind: the word of
 * a thing that was withdrawn, as plain words with no pill. */
export const RULE_WITHDRAWN = VIOLATION.withdrawn.text;

/** The violations that are not closed, those that need a notice and those
 * that have one: a choice of the list's filter. It stands for two states
 * and is no state of one violation, so it has no pill and no page writes
 * it. */
export const VIOLATIONS_OPEN = "Open";

/** The violations that are closed, as put right and as withdrawn: a choice
 * of the list's filter, for two states as well. */
export const VIOLATIONS_CLOSED = "Closed";

/** The days of a week by the number a rule line stores for the day trash
 * is collected: 0 for Monday to 6 for Sunday. */
export const WEEKDAY: Record<0 | 1 | 2 | 3 | 4 | 5 | 6, string> = {
  0: "Monday",
  1: "Tuesday",
  2: "Wednesday",
  3: "Thursday",
  4: "Friday",
  5: "Saturday",
  6: "Sunday",
};

/** A weekday in words by its stored number; an empty text for a number
 * that is none of the seven, and for none. */
export function weekdayInWords(weekday: number | null | undefined): string {
  return weekday !== null &&
    weekday !== undefined &&
    Object.hasOwn(WEEKDAY, weekday)
    ? WEEKDAY[weekday as keyof typeof WEEKDAY]
    : "";
}

/**
 * A year of a reserve plan (docs/specs/f1-reserve-fund-planner.md) that ends
 * below the least the board wants in the fund, or below zero: a person
 * decides what to do about it. A year at or above both has no state and no
 * pill.
 */
export const RESERVE_YEAR: Record<"below_floor" | "below_zero", State> = {
  below_floor: { text: "Below the floor", colour: "amber" },
  below_zero: { text: "Below zero", colour: "amber" },
};

/** Every table of states that holds words, by a name for each. */
export const STATES = {
  bill: BILL,
  email: EMAIL,
  invoiceCheck: INVOICE_CHECK,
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
  vendorStanding: VENDOR_STANDING,
  vendorRecord: VENDOR_RECORD,
  outcome: OUTCOME,
  due: DUE,
  violation: VIOLATION,
  photograph: PHOTOGRAPH,
  ownerEmail: OWNER_EMAIL,
  ownerQuestion: OWNER_QUESTION,
  vendorInvoice: VENDOR_INVOICE,
  vendorSubmission: VENDOR_SUBMISSION,
  vendorSent: VENDOR_SENT,
  ownQuestion: OWN_QUESTION,
  ownChange: OWN_CHANGE,
  architecturalRequest: ARCHITECTURAL_REQUEST,
  silenceApproves: SILENCE_APPROVES,
  silenceMeaning: SILENCE_MEANING,
  architecturalReading: ARCHITECTURAL_READING,
  sheetReading: SHEET_READING,
  reserveYear: RESERVE_YEAR,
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
// a questionnaire, a drafted report, a photograph or an owner's email. Each
// is the thing's own table. A request to change a home is decided apart from
// what was read of it, so its reading has a table beside the request's.
const RUN: Record<RunKind, Record<string, State>> = {
  invoice_coding: EMAIL,
  questionnaire_draft: QUESTIONNAIRE,
  board_report_draft: REPORT,
  photograph_reading: PHOTOGRAPH,
  owner_reply_draft: OWNER_EMAIL,
  assistant_reading: OWNER_QUESTION,
  architectural_reading: ARCHITECTURAL_READING,
  sheet_reading: SHEET_READING,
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

/**
 * The state of a vendor's standing, as a pill shows it: the table's for
 * the five whose words are fixed; for the two that expire soon, their
 * words with the answer's own number of days, amber; and none for a
 * vendor in good standing, and for an answer that holds no standing.
 *
 * Whoever adds a state to the server's `StandingState` adds its words
 * here: the file does not compile without them, and a test asks this
 * function for every name of the generated schema.
 */
export function standingState(
  standing: Standing | null | undefined,
): State | null {
  if (standing === null || standing === undefined) {
    return null;
  }
  switch (standing.state) {
    case "no_tax_form":
    case "insurance_missing":
    case "insurance_expired":
    case "license_expired":
    case "insurance_below":
      return VENDOR_STANDING[standing.state];
    case "insurance_expiring":
      return {
        text: `Insurance expires within ${standing.soon_days} days`,
        colour: "amber",
      };
    case "license_expiring":
      return {
        text: `License expires within ${standing.soon_days} days`,
        colour: "amber",
      };
    case "good":
      return null;
    default:
      // No name of the schema comes here: the line does not compile if
      // one does.
      standing.state satisfies never;
      return null;
  }
}

/**
 * The state of one row of a certificate or of a license, as a pill shows
 * it: the table's for one that has run out; "Expires within" and the
 * number of days handed in for one that expires soon, amber; and none for
 * the three that are plain words, which `VENDOR_RECORD_WORDS` holds.
 */
export function recordState(
  state: string | null | undefined,
  soonDays: number,
): State | null {
  if (state === "expired") {
    return VENDOR_RECORD.expired;
  }
  if (state === "expiring") {
    return { text: `Expires within ${soonDays} days`, colour: "amber" };
  }
  return null;
}

/**
 * The state of a thing that is due by a day, as a pill shows it:
 * `DUE.overdue` where the thing still waits and the day handed in as `on`
 * is after its day, by the whole days `daysBetween` counts between the
 * two texts. None for a thing due on that day or after it, for a thing
 * that does not wait, which is a paid bill or a finalized questionnaire,
 * for a null day and for a text that is no day. `on` is the reader's own
 * day, which `today()` gives: nothing here reads a clock.
 */
export function dueState(
  day: string | null | undefined,
  on: string,
  waits: boolean,
): State | null {
  if (!waits || day === null || day === undefined) {
    return null;
  }
  const past = daysBetween(day, on);
  return past !== null && past > 0 ? DUE.overdue : null;
}
