import { expect, test } from "vitest";
import { formatCents } from "./money";

// Each expected string is written out, never computed.
test("formats integer cents with a comma every three digits and two decimals", () => {
  expect(formatCents(0)).toBe("");
  expect(formatCents(5)).toBe("0.05");
  expect(formatCents(100)).toBe("1.00");
  expect(formatCents(123456)).toBe("1,234.56");
  expect(formatCents(100000000)).toBe("1,000,000.00");
});

// 2^53 - 2 and 2^53 - 1 cents: dividing by 100 in floating point gets the
// last two digits of these wrong.
test("formats the largest exact integers to the cent", () => {
  expect(formatCents(9007199254740990)).toBe("90,071,992,547,409.90");
  expect(formatCents(9007199254740991)).toBe("90,071,992,547,409.91");
  expect(Number.MAX_SAFE_INTEGER).toBe(9007199254740991);
});

// The boundaries of the grouping, and amounts below a dollar.
test("groups the digits at every boundary", () => {
  expect(formatCents(1)).toBe("0.01");
  expect(formatCents(10)).toBe("0.10");
  expect(formatCents(99)).toBe("0.99");
  expect(formatCents(99999)).toBe("999.99");
  expect(formatCents(100000)).toBe("1,000.00");
  expect(formatCents(12345678)).toBe("123,456.78");
  expect(formatCents(99999999)).toBe("999,999.99");
  expect(formatCents(-123456)).toBe("-1,234.56");
});

// A fraction of a cent, or a number too large to be exact, is a bug in the
// caller and is not shown as if it were money.
test("refuses a number that is not a whole number of cents", () => {
  expect(() => formatCents(1.5)).toThrow(RangeError);
  expect(() => formatCents(9007199254740992)).toThrow(RangeError);
  expect(() => formatCents(Number.NaN)).toThrow(RangeError);
});
