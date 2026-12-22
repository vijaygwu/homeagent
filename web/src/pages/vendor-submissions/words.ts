// The words of the invoice inbox's tab **From vendors**
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "What the staff see"). A
// state's words and its colour are `web/src/states.ts`'s, and what a form
// says where the ledger refuses a bill is `../billRefusals.ts`'s.
import { dayInWords } from "../../dates";
import { formatCents } from "../../money";
import { NOT_ALLOWED, NOT_SAVED } from "../billRefusals";
import type { Refused } from "../owner-emails/words";
import type { Bill, Detail } from "./reading";

/** What stands under the name of an association the vendor typed. */
export const TYPED_BY_THE_VENDOR = "typed by the vendor";

/** What an empty list says: under Not finished, and under any other
 * choice. */
export const NONE_WAITS = "No invoice from a vendor waits.";
export const NONE = "No invoices from vendors.";

export const NOT_FOUND = "This invoice was not found.";

/** After a call that brought no answer. */
export const UNKNOWN =
  "The result is not known. The invoice has been fetched again.";
/** Where asking again failed: nothing else is sent until it is there. */
export const UNKNOWN_NOT_FETCHED =
  "The result is not known. The invoice could not be fetched again.";
/** Where the key of the invoice's bill holds another call. */
export const KEY_HELD =
  "Something was already recorded for this invoice. It has been fetched again.";

/** What stands above the fields of the form that records the bill. */
export const FROM_THE_VENDOR =
  "These fields came from the vendor. Check them before you record the bill.";

/** What stands under the field of a reason. */
export const THE_VENDOR_READS_THIS = "The vendor reads this.";
export const REASON_NEEDED = "Write a reason of up to 500 characters.";

/** What a returned one says that the vendor sent again with its number. */
export const SENT_AGAIN = "The vendor has sent this invoice again.";

/** What a returned one says beside the button that records its bill. */
export function returnedWarning(day: string): string {
  return `This was returned on ${dayInWords(day)}. The vendor may have sent it again under another number.`;
}

/** Where the invoice agent's proposal of the same bill waits. */
export const PROPOSED =
  "The invoice agent has proposed a bill of this vendor with this number, from an email.";

const RETURN_REFUSALS: Record<string, string> = {
  already_on_record:
    "A bill with this number was recorded. It can no longer be returned.",
  already_returned: "Another person returned this already.",
};

/** Whether a refusal of a return says that the invoice is no longer as the
 * page shows it: it is then asked again. */
export function changedSince(refused: Refused): boolean {
  return (
    refused.status === 409 &&
    refused.code !== undefined &&
    Object.hasOwn(RETURN_REFUSALS, refused.code)
  );
}

/** The words of a refusal of a return. */
export function returnRefusal(refused: Refused): string {
  if (refused.status === 403) {
    return NOT_ALLOWED;
  }
  if (refused.status === 404 && refused.code === "not_found") {
    return NOT_FOUND;
  }
  if (refused.status === 422) {
    return REASON_NEEDED;
  }
  if (refused.status === 409 && refused.code !== undefined) {
    return RETURN_REFUSALS[refused.code] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}

/**
 * A line for each value of the bill that differs from what the vendor
 * sent, with what the vendor sent. An association the vendor chose is
 * compared by its id, and one it typed by the name, character for
 * character.
 */
export function differences(sent: Detail, bill: Bill): string[] {
  const lines: string[] = [];
  if (bill.invoice_number !== sent.invoice_number) {
    lines.push(
      `The invoice number differs: the vendor sent ${sent.invoice_number}.`,
    );
  }
  const sameAssociation =
    sent.association.id === null
      ? bill.association_name === sent.association.name
      : bill.association_id === sent.association.id;
  if (!sameAssociation) {
    lines.push(
      `The association differs: the vendor ${sent.association.id === null ? "typed" : "chose"} ${sent.association.name}.`,
    );
  }
  if (bill.invoice_date !== sent.invoice_date) {
    lines.push(
      `The invoice date differs: the vendor sent ${dayInWords(sent.invoice_date)}.`,
    );
  }
  if (bill.amount_cents !== sent.amount_cents) {
    lines.push(
      `The amount differs: the vendor sent ${formatCents(sent.amount_cents)}.`,
    );
  }
  return lines;
}
