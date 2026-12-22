import { expect, test } from "vitest";
import {
  addCents,
  figureCents,
  formatCents,
  requiredMoney,
  tableCents,
} from "./money";
import bankSource from "./pages/Bank.tsx?raw";
import monthControlSource from "./pages/MonthControl.tsx?raw";
import statementsSource from "./pages/Statements.tsx?raw";
import sheetsSource from "./pages/statementSheets.tsx?raw";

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

// --- The money pages (docs/specs/u6-money-pages.md, U6-1 and U6-14) ----------

// The largest whole number a browser holds exactly, in cents.
const LARGEST = 9007199254740991;

// protects=U6-1: a figure of a table of the two money pages is written as an accountant expects it: a negative in parentheses, a zero as a dash, the one character U+2013, and every other amount as "1,234.56", to the cent for the largest exact number;
// fails_when=a negative is written with a minus sign, a zero is left as an empty text or written "0.00", the dash is a hyphen or a longer dash, a digit of the largest exact number is wrong, or a number that is no whole number of cents is written as money;
// no_claim=each expected text is written out here; which cells of a page hold a figure and which stay empty is each page's own test.
test("a figure of a table is in parentheses when negative, and a dash when zero", () => {
  expect(tableCents(0)).toBe("\u2013");
  expect(tableCents(0)).toHaveLength(1);
  expect(tableCents(5)).toBe("0.05");
  expect(tableCents(123456)).toBe("1,234.56");
  expect(tableCents(-123456)).toBe("(1,234.56)");
  expect(tableCents(-5)).toBe("(0.05)");
  expect(tableCents(LARGEST)).toBe("90,071,992,547,409.91");
  expect(tableCents(-LARGEST)).toBe("(90,071,992,547,409.91)");

  // What `formatCents` refuses, this refuses.
  for (const refused of [1.5, LARGEST + 1, Number.NaN, -1.5, -LARGEST - 1]) {
    expect(() => formatCents(refused), String(refused)).toThrow(RangeError);
    expect(() => tableCents(refused), String(refused)).toThrow(RangeError);
  }
});

// protects=U6-1: a figure of the reconciliation's sum and a figure in a sentence is written as a figure of a table is, but a zero is "0.00", so that a reconciled month ends in "Difference 0.00";
// fails_when=a zero is written as a dash or as nothing in the sum, a negative is written with a minus sign, or a number that is no whole number of cents is written as money;
// no_claim=each expected text is written out here.
test("a figure of the sum writes a zero out, and a negative in parentheses", () => {
  expect(figureCents(0)).toBe("0.00");
  expect(figureCents(-150)).toBe("(1.50)");
  expect(figureCents(150)).toBe("1.50");
  expect(figureCents(116000)).toBe("1,160.00");
  expect(figureCents(-LARGEST)).toBe("(90,071,992,547,409.91)");
  for (const refused of [1.5, LARGEST + 1, Number.NaN, -1.5, -LARGEST - 1]) {
    expect(() => formatCents(refused), String(refused)).toThrow(RangeError);
    expect(() => figureCents(refused), String(refused)).toThrow(RangeError);
  }
});

// protects=U6-1 and U6-14: neither function ever writes a minus sign, a dollar sign or an empty text, whatever the amount, so that money reads one way on both pages and a cell that holds an amount is never empty;
// fails_when=for an amount of the list, one of the two writes a hyphen, a minus sign, a dollar sign, nothing, or anything but digits, commas, one point, a pair of parentheses and the dash;
// no_claim=a list of amounts, not every amount; `formatCents`, which every other page writes with, is as it was and writes a minus sign.
test("neither writes a minus sign, a dollar sign or an empty text", () => {
  const amounts = [
    0,
    1,
    -1,
    5,
    -5,
    99,
    -99,
    100,
    -100,
    123456,
    -123456,
    -350000,
    -250000,
    100000000,
    -100000000,
    LARGEST,
    -LARGEST,
  ];
  for (const cents of amounts) {
    for (const text of [tableCents(cents), figureCents(cents)]) {
      expect(text, String(cents)).not.toBe("");
      // No hyphen and no minus sign, U+2212, and no dollar sign.
      expect(text, String(cents)).not.toMatch(/[-\u2212$]/);
      expect(text, String(cents)).toMatch(
        /^(\u2013|\(?\d{1,3}(,\d{3})*\.\d{2}\)?)$/,
      );
      // A pair of parentheses, or none.
      expect(text.startsWith("("), String(cents)).toBe(text.endsWith(")"));
      expect(text.startsWith("("), String(cents)).toBe(cents < 0);
    }
  }
  // The other pages' function is as it was.
  expect(formatCents(-123456)).toBe("-1,234.56");
  expect(formatCents(0)).toBe("");
});

// protects=U6-1 and ledger rule 6: a sum the two pages work out is a sum of whole cents, and one a browser cannot hold exactly is refused and never shown rounded: a term, a step of the sum and the result are each held to it;
// fails_when=the sum is wrong, a term that is no whole number is added, a result one cent above the largest exact number is returned, or three amounts that pass above it on their way to a result that fits are added without a refusal;
// no_claim=the refusal is a RangeError; what a page shows when it is refused is the page's own test.
test("addCents adds whole cents and refuses what cannot be held exactly", () => {
  expect(addCents()).toBe(0);
  expect(addCents(5)).toBe(5);
  expect(addCents(116000, 20000, -7000)).toBe(129000);
  expect(addCents(100000, 30000, -14000)).toBe(116000);
  expect(addCents(-150, 150)).toBe(0);
  expect(addCents(1, 2, 3, 4)).toBe(10);
  // The largest exact number is a result, and its negative one.
  expect(addCents(LARGEST - 1, 1)).toBe(LARGEST);
  expect(addCents(-LARGEST + 1, -1)).toBe(-LARGEST);

  // A term that is no whole number.
  expect(() => addCents(1, 1.5)).toThrow(RangeError);
  expect(() => addCents(Number.NaN)).toThrow(RangeError);
  expect(() => addCents(1, Number.POSITIVE_INFINITY)).toThrow(RangeError);
  expect(() => addCents(LARGEST + 1)).toThrow(RangeError);
  // A result one cent above the largest exact number.
  expect(() => addCents(LARGEST, 1)).toThrow(RangeError);
  expect(() => addCents(-LARGEST, -1)).toThrow(RangeError);
  // Three that pass above it on their way to a result that fits.
  expect(() => addCents(LARGEST, 1, -1)).toThrow(RangeError);
  expect(() => addCents(LARGEST, LARGEST, -LARGEST)).toThrow(RangeError);
  // In another order the same three never pass above it.
  expect(addCents(LARGEST, -1, 1)).toBe(LARGEST);
  // A term is held by itself, whatever the sum then comes to. A part of a
  // cent added to the largest exact number is lost in the sum, which is
  // again that number; and a term above the largest exact number can
  // bring a sum to a number that fits. Neither is added.
  expect(LARGEST + 0.4).toBe(LARGEST);
  expect(() => addCents(LARGEST, 0.4)).toThrow(RangeError);
  expect(Number.isSafeInteger(-5 + (LARGEST + 3))).toBe(true);
  expect(() => addCents(-5, LARGEST + 3)).toThrow(RangeError);
  expect(() => addCents(LARGEST + 3, -5)).toThrow(RangeError);
});

// protects=U6-14: the two money pages write money in one way: neither page, nor a file made for them, names the other pages' function, so that no amount of them is written with a minus sign or left empty for a zero;
// fails_when=the source of Bank.tsx, Statements.tsx, statementSheets.tsx or MonthControl.tsx names `formatCents`, in its code or in a comment, or one of the two pages or their tables no longer takes its functions from money.ts;
// no_claim=the four files are read as text; what a page then draws is each page's own test.
test("the money pages and their files do not name formatCents", () => {
  const sources = {
    "Bank.tsx": bankSource,
    "Statements.tsx": statementsSource,
    "statementSheets.tsx": sheetsSource,
    "MonthControl.tsx": monthControlSource,
  };
  for (const [name, source] of Object.entries(sources)) {
    expect(source.length, name).toBeGreaterThan(500);
    expect(source, name).not.toMatch(/formatCents/);
  }
  // The files that write an amount take the functions that write it from
  // money.ts.
  expect(bankSource).toMatch(
    /import \{ addCents, figureCents, tableCents \} from "\.\.\/money";/,
  );
  expect(sheetsSource).toMatch(
    /import \{ addCents, tableCents \} from "\.\.\/money";/,
  );
});

// --- The insurance a vendor must carry (docs/specs/v3-insurance-required.md) ---

// protects=an amount in a sentence on the insurance a vendor must carry carries the dollar sign and every digit;
// fails_when=the sign, a comma or a cent is missing, or a number that is no whole number of cents is written as money;
// no_claim=which sentences of a page use it is the pages' own tests'.
test("an amount of insurance in a sentence carries the dollar sign", () => {
  expect(requiredMoney(100_000_000)).toBe("$1,000,000.00");
  expect(requiredMoney(50_000_000)).toBe("$500,000.00");
  expect(requiredMoney(99_999_999)).toBe("$999,999.99");
  expect(requiredMoney(100_000_000_000)).toBe("$1,000,000,000.00");
  expect(requiredMoney(1)).toBe("$0.01");
  expect(requiredMoney(0)).toBe("$0.00");
  expect(() => requiredMoney(1.5)).toThrow(RangeError);
});
