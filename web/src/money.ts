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
