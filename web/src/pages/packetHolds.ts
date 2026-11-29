// What a board packet holds of the things boards commonly review
// (docs/specs/b1-the-boards-monthly-list.md): the one place that reads it.
//
// What a packet holds is read from the packet: from its `content_version`
// and its content to an answer for each of the eight things. There is one
// rule for each content version this file knows. For a version it does not
// know it answers nothing, so that the page never says of a packet what
// was not read in it. Whoever adds a content version adds its rule here.
//
// The rule reads the content and changes none.
import type { components } from "../api/schema";

type PacketContent = components["schemas"]["PacketContentOut"];

/** The eight things of the list, in the order the page shows them. */
export const THINGS = [
  "operating-reconciliation",
  "reserve-reconciliation",
  "budget",
  "bank-statements",
  "income-statement",
  "check-register",
  "general-ledger",
  "owners-behind",
] as const;
export type Thing = (typeof THINGS)[number];

/** Whether a packet holds a thing: whole, in part, or not. */
export type Held = "in" | "part" | "not";

/** A packet of content version 1. Its content has eight keys: the four
 * statements, the cash accounts, each bank account's reconciliation in
 * totals, the payments made to vendors and a summary. It holds no bank's
 * fee, no transfer, no general ledger and no document of a bank. */
function versionOne(content: PacketContent): Record<Thing, Held> {
  const reconciled = (fund: string): Held =>
    content.bank_accounts.some((item) => item.fund.code === fund)
      ? "in"
      : "not";
  return {
    "operating-reconciliation": reconciled("operating"),
    "reserve-reconciliation": reconciled("reserve"),
    budget: content.income_statement.budget === null ? "not" : "in",
    "bank-statements": "not",
    "income-statement": "in",
    // The payments to vendors are in it; a bank's fee and a transfer
    // between the funds are not, whatever the month holds.
    "check-register": "part",
    "general-ledger": "not",
    "owners-behind": "in",
  };
}

/**
 * What a packet holds of the eight things, by the rule of its content
 * version; null for a version this file has no rule for.
 */
export function packetHolds(
  contentVersion: number,
  content: PacketContent,
): Record<Thing, Held> | null {
  if (contentVersion === 1) {
    return versionOne(content);
  }
  return null;
}
