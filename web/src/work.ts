// The words of a kind of work (docs/specs/u4-what-waits-first.md): what a
// kind's card is headed by on Work, and how a count of its items reads, on
// Today and in a line of bills on Work. Today and Work both read them here.
//
// The table is keyed by the kinds of the generated schema, so that the
// type check refuses a kind left out. It holds words and no state: a state's
// words and its colour are in `web/src/states.ts`.
import type { components } from "./api/schema";

export type Kind = components["schemas"]["WorkKindOut"]["kind"];

type KindWords = {
  /** What the kind's card is headed by. */
  heading: string;
  /** What follows the count of one item, and of any other number. */
  one: string;
  several: string;
};

export const KIND_WORDS: Record<Kind, KindWords> = {
  proposal: {
    heading: "Proposals to decide",
    one: "proposal to decide",
    several: "proposals to decide",
  },
  invoice_email: {
    heading: "Invoice emails for a person",
    one: "invoice email for a person",
    several: "invoice emails for a person",
  },
  bill_to_approve: {
    heading: "Bills to approve",
    one: "bill to approve",
    several: "bills to approve",
  },
  bill_to_pay: {
    heading: "Bills to pay",
    one: "bill to pay",
    several: "bills to pay",
  },
  bank_to_reconcile: {
    heading: "Bank accounts to reconcile",
    one: "bank account to reconcile",
    several: "bank accounts to reconcile",
  },
  month_to_close: {
    heading: "Months ready to close",
    one: "month ready to close",
    several: "months ready to close",
  },
  packet_to_make: {
    heading: "Packets to make",
    one: "packet to make",
    several: "packets to make",
  },
  // The violations of one association that wait for a notice, as one line
  // with their count (docs/specs/m4-7-1-inspections.md).
  violation_to_notice: {
    heading: "Violations that need a notice",
    one: "violation needs a notice",
    several: "violations need a notice",
  },
  // The photographs of one round that need a person, as one line with
  // their count and the day the round was walked
  // (docs/specs/m4-7-2-photograph-reading.md).
  photograph_to_look_at: {
    heading: "Photographs that need a person",
    one: "photograph needs a person",
    several: "photographs need a person",
  },
  // An owner's email that is not finished: a person answers it or sets it
  // aside (docs/specs/m4-2-1-owner-emails.md).
  owner_email: {
    heading: "Owner emails to answer",
    one: "owner email to answer",
    several: "owner emails to answer",
  },
  // A question an owner asked in the portal that is not finished: a person
  // replies to it or closes it (docs/specs/m4-3-homeowner-assistant.md).
  owner_question: {
    heading: "Owner questions to answer",
    one: "owner question to answer",
    several: "owner questions to answer",
  },
  // An invoice a vendor sent that is no bill and was not returned: a person
  // records it or returns it
  // (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
  vendor_submission: {
    heading: "Vendor invoices to record",
    one: "vendor invoice to record",
    several: "vendor invoices to record",
  },
  // A request to change the outside of a home that waits: the association
  // decides, and a person records what was decided
  // (docs/specs/m2-3-architectural-requests.md).
  architectural_request: {
    heading: "Architectural requests to decide",
    one: "architectural request to decide",
    several: "architectural requests to decide",
  },
  // The bills picked for a check that a person checks before seeing what the
  // agent wrote, as one line of the company with their count: the
  // association of each is part of the answer it hides
  // (docs/specs/a1-agent-track-record.md).
  bill_to_check: {
    heading: "Bills to check",
    one: "bill to check",
    several: "bills to check",
  },
};

/** The fourteen kinds, in the order the queue gives them. */
export const KINDS = Object.keys(KIND_WORDS) as Kind[];

/** The kind an address names; undefined when it names none, or one there
 * is not. */
export function kindOf(value: string | null): Kind | undefined {
  return KINDS.find((kind) => kind === value);
}

/** A count of a kind's items with its noun: "1 bill to approve",
 * "24 bills to pay". */
export function kindCount(kind: Kind, count: number): string {
  const words = KIND_WORDS[kind];
  return `${count} ${count === 1 ? words.one : words.several}`;
}
