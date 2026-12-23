// An amount a person typed, read into whole cents
// (docs/specs/i2-a-next-step-in-the-inbox.md). The forms
// that record a bill, the page a vendor sends an invoice from, the two forms
// of the insurance a vendor must carry
// (docs/specs/v3-insurance-required.md) and the form of a reserve plan
// (docs/specs/f1-reserve-fund-planner.md) read their amounts here, and
// nothing else does.
//
// The amount has one form: an optional dollar sign, digits with or without
// a comma between each group of three, and either no cents or a point and
// two digits. "1250", "1,250.00" and "$1,250.00" are 125000. Anything else
// is no amount: a page then says so and sends nothing.
//
// The text alone is read. The dollars and the cents are written one after
// the other and taken as one whole number, so that nothing is multiplied
// out of a fraction and nothing is rounded. This file only reads: an
// amount is written by `web/src/money.ts`.

// The one pattern: beside it and the comments, this file holds no stroke.
const AMOUNT = /^[$]?([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:[.]([0-9]{2}))?$/;

// The most digits a number of dollars may have: with its two digits of
// cents it stays under the most a bill may be, a million million cents.
const MOST_DIGITS = 10;

/**
 * The whole cents of an amount typed as dollars and cents, or null for a
 * text that is no amount: one in another form, one of nothing, and one
 * larger than a bill may be. The white space at the two ends of the text
 * is not part of it.
 */
export function centsOf(text: string): number | null {
  const found = AMOUNT.exec(text.trim());
  if (found === null) {
    return null;
  }
  const dollars = (found[1] ?? "").replaceAll(",", "");
  if (dollars.length > MOST_DIGITS) {
    return null;
  }
  // The dollars and then the two digits of the cents, as one whole number.
  const cents = Number(`${dollars}${found[2] ?? "00"}`);
  return Number.isSafeInteger(cents) && cents > 0 ? cents : null;
}
