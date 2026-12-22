// What the owner's pages say of a home and of its activity
// (docs/specs/m2-3-architectural-requests.md, "The owner's home page"). A
// day and a month are written by `dates.ts`, and an amount by `money.ts`.
import { dayInWords, monthInWords } from "../dates";
import { formatCents } from "../money";
import type { ActivityItem, PortalUnit } from "./client";

/** A home's street without the zeros at its front: the stored street keeps
 * a number as long as its label. A street of nothing but zeros before its
 * name is left as it is. */
export function streetInWords(street: string): string {
  return street.replace(/^0+(?=[1-9])/, "");
}

/** A home on one line, for a sentence and for a choice of homes. */
export function homeInWords({
  label,
  street,
}: {
  label: string;
  street: string;
}): string {
  return `${streetInWords(street)} (home ${label})`;
}

/** An amount in a sentence: `formatCents` writes nothing for zero. */
export function dollars(cents: number): string {
  return `$${cents === 0 ? "0.00" : formatCents(cents)}`;
}

const ASSESSMENT = /^Assessment ([0-9]{4}-(?:0[1-9]|1[0-2]))$/;

/** What an item of the activity is. An assessment is sent with its month as
 * "Assessment 2025-02". Any other description is shown as it is sent. */
export function descriptionInWords(item: ActivityItem): string {
  const month = ASSESSMENT.exec(item.description)?.[1];
  return month === undefined
    ? item.description
    : `${monthInWords(month)} assessment`;
}

/** The three parts of the balance's one sentence. The middle one is set
 * large, and the first is absent where nothing is owed. */
export function balanceParts(
  unit: PortalUnit,
  asOf: string,
): { before: string | null; figure: string; after: string } {
  const after = `as of ${dayInWords(asOf)}.`;
  if (unit.balance_cents > 0) {
    return { before: "You owe", figure: dollars(unit.balance_cents), after };
  }
  if (unit.balance_cents < 0) {
    return {
      before: "You have a credit of",
      figure: dollars(-unit.balance_cents),
      after,
    };
  }
  return { before: null, figure: "Nothing is owed", after };
}
