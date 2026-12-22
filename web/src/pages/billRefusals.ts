// What a form that records a bill says where the ledger refuses it: the one
// place for the two forms that send `record_vendor_invoice`, the invoice
// inbox's (docs/specs/i2-a-next-step-in-the-inbox.md) and the one on an
// invoice a vendor sent (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
//
// The words of a key that holds another call and of a call with no answer
// say what was then asked again, an email or a vendor's invoice, and are
// each form's own. The table of an approval's refusals is the inbox page's.

export const NOT_ALLOWED = "Your role cannot do this.";
export const NOT_SAVED = "Could not save. Try again.";
export const AMOUNT_NOT_READ =
  "Write the amount as dollars and cents, as in 1,250.00.";

/** The words of a refusal that names its reason, by its code. */
export const BILL_REFUSALS: Record<string, string> = {
  duplicate: "This vendor already has an invoice with that number.",
  no_period: "The books have no month for that date.",
  period_closed: "That month is closed.",
  vendor_inactive: "That vendor is inactive.",
  wrong_association: "That account is not this association's.",
  not_expense_account: "That account is not an expense account.",
};
export const BILL_NOT_FOUND =
  "The association, the vendor or the account was not found.";
export const BILL_NOT_VALID =
  "The bill is not valid. Check the number, the day, the amount and the description.";

/** What a form says to a refusal of the ledger's command, by its status
 * and its code. */
export function billRefusal(
  status: number,
  errorCode: string | undefined,
): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (status === 404 && errorCode === "not_found") {
    return BILL_NOT_FOUND;
  }
  if (status === 422 && errorCode === "validation_error") {
    return BILL_NOT_VALID;
  }
  if (status === 409 && errorCode !== undefined) {
    return BILL_REFUSALS[errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}
