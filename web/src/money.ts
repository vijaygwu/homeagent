// Money on the screens. Amounts arrive as integer cents and are formatted
// with string and integer arithmetic only: no division, no floating point.

/**
 * Integer cents as "1,234.56". Zero is the empty string, so that a zero is
 * shown as an empty cell.
 *
 * The digits are taken from the integer's own decimal form, which is exact
 * for every integer a browser reads from JSON exactly. Dividing by 100
 * instead would round the largest of them.
 */
export function formatCents(cents: number): string {
  if (!Number.isSafeInteger(cents)) {
    throw new RangeError(`not a whole number of cents: ${cents}`);
  }
  if (cents === 0) {
    return "";
  }
  // At least three digits, so that 5 cents reads "0.05".
  const digits = String(cents < 0 ? -cents : cents).padStart(3, "0");
  const whole = digits.slice(0, -2);
  const groups: string[] = [];
  for (let end = whole.length; end > 0; end -= 3) {
    groups.unshift(whole.slice(Math.max(0, end - 3), end));
  }
  return `${cents < 0 ? "-" : ""}${groups.join(",")}.${digits.slice(-2)}`;
}

/**
 * An amount in a sentence on the insurance a vendor must carry
 * (docs/specs/v3-insurance-required.md): "$1,000,000.00", with the dollar
 * sign those sentences carry. A table's amounts have none, and are written
 * by `formatCents`, which writes the digits here too; an amount of nothing
 * is written out, as a sentence has no empty cell.
 */
export function requiredMoney(cents: number): string {
  return `$${cents === 0 ? "0.00" : formatCents(cents)}`;
}

// --- The money pages ---------------------------------------------------------
//
// The Bank reconciliation page and the Statements page write money as an
// accountant expects it (docs/specs/u6-money-pages.md): a negative figure in
// parentheses and never with a minus sign, and a zero as a dash in a table
// and as "0.00" in a sum and in a sentence. Every amount of those two pages
// is written by one of the two functions below, and every sum they work out
// is made by `addCents`. Neither page calls `formatCents`.

/** What a table writes for an amount of nothing: an en dash, U+2013. */
const DASH = "\u2013";

/**
 * An amount that is not zero: "1,234.56", and "(1,234.56)" for a negative
 * one. It refuses what `formatCents` refuses, since that function writes
 * the digits.
 */
function signedCents(cents: number): string {
  return cents < 0 ? `(${formatCents(-cents)})` : formatCents(cents);
}

/**
 * A figure of a table: "1,234.56", a negative figure in parentheses,
 * "(1,234.56)", and a zero as a dash. The dash says that the amount in that
 * place is nothing; a cell that stays empty says that the column has no
 * figure for the row at all, and is not written by this function.
 */
export function tableCents(cents: number): string {
  if (!Number.isSafeInteger(cents)) {
    throw new RangeError(`not a whole number of cents: ${cents}`);
  }
  return cents === 0 ? DASH : signedCents(cents);
}

/**
 * A figure of the reconciliation's sum and a figure in a sentence: as
 * `tableCents` writes it, but a zero is "0.00", so that a reconciled month
 * ends in "Difference 0.00".
 */
export function figureCents(cents: number): string {
  if (!Number.isSafeInteger(cents)) {
    throw new RangeError(`not a whole number of cents: ${cents}`);
  }
  return cents === 0 ? "0.00" : signedCents(cents);
}

/**
 * The sum of whole cents. An amount is taken away by adding it with its
 * sign turned. It refuses, with a `RangeError`, a term, a step of the sum
 * or a result that is not a whole number a browser holds exactly: past
 * that, adding rounds, and a rounded sum must not be shown as money. The
 * steps are held as well as the result, so that three amounts that pass
 * above the largest exact number on their way to a sum that fits are
 * refused and not added wrongly.
 */
export function addCents(...cents: number[]): number {
  let sum = 0;
  for (const term of cents) {
    if (!Number.isSafeInteger(term)) {
      throw new RangeError(`not a whole number of cents: ${term}`);
    }
    sum += term;
    if (!Number.isSafeInteger(sum)) {
      throw new RangeError("a sum of cents is too large to be exact");
    }
  }
  return sum;
}
