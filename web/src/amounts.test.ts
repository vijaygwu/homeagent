// An amount a person typed, read into whole cents (I2-33 of
// docs/specs/i2-a-next-step-in-the-inbox.md).
import { expect, test } from "vitest";
import { centsOf } from "./amounts";

/**
 * The file itself, read from the disk. The tests run in Node, whose types
 * the screens do not have, so the functions used are described here, as
 * the style sheet's test describes its own. Vitest runs in `web/`.
 */
type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const source = node.process
  .getBuiltinModule("node:fs")
  .readFileSync(`${node.process.cwd()}/src/amounts.ts`, "utf8");

// protects=I2-33 and ledger rule 6: an amount a person types on the form that records a bill by hand is sent as the whole cents it says, and a text that is no amount is sent as nothing;
// fails_when=one of the three forms the spec names does not come to 125000; an amount is read with a comma in the wrong place, with one digit of cents or three, with a sign, as a number written with an exponent, from nothing, or from more digits than a bill may have; an amount of nothing is taken; or a fraction of a cent comes of a multiplication, as 4.35 read as a number and multiplied by a hundred does;
// no_claim=texts written out here; what the form does with the cents is the page's own test.
test("an amount typed as dollars and cents is its whole cents, and anything else is none", () => {
  // The three forms of the spec.
  expect(centsOf("1250")).toBe(125000);
  expect(centsOf("1,250.00")).toBe(125000);
  expect(centsOf("$1,250.00")).toBe(125000);
  // Digits with or without a comma between each group of three, and
  // either no cents or a point and two digits.
  const amounts: [string, number][] = [
    ["1", 100],
    ["0.01", 1],
    ["$0.50", 50],
    ["12.50", 1250],
    ["999", 99900],
    ["1,000", 100000],
    ["$1250", 125000],
    ["1250.00", 125000],
    ["12,345,678.90", 1234567890],
    ["1234567.89", 123456789],
    // Amounts a number with a fraction does not hold exactly.
    ["4.35", 435],
    ["1.15", 115],
    ["8.20", 820],
    ["1,000,000.07", 100000007],
    // The most a number of dollars may be: ten digits.
    ["9999999999.99", 999999999999],
    ["9,999,999,999.99", 999999999999],
    // The white space at the two ends is not part of the amount.
    ["  1,250.00 ", 125000],
  ];
  for (const [text, cents] of amounts) {
    expect(centsOf(text), text).toBe(cents);
  }
  // No amount.
  const none = [
    "0",
    "0.00",
    "$0",
    "1,25",
    "12.5",
    "1.234",
    "-5",
    "1e3",
    " ",
    "",
    // Eleven digits of dollars.
    "12345678901",
    "10,000,000,000.00",
    "1,2500",
    "12,50.00",
    ",250",
    "1250.",
    ".50",
    "$",
    "$$5",
    "5$",
    "1 250",
    "1.250,00",
    "+5",
    "5.00 USD",
    "one",
    "0x10",
    "Infinity",
    "NaN",
    "１２",
  ];
  for (const text of none) {
    expect(centsOf(text), JSON.stringify(text)).toBeNull();
  }
  // Every amount that is read is a whole number above nothing.
  for (const [text] of amounts) {
    const cents = centsOf(text);
    expect(Number.isInteger(cents), text).toBe(true);
    expect(cents, text).toBeGreaterThan(0);
  }
});

// protects=I2-33, ledger rule 6 and look rule 1: the file that reads an amount works on its text alone: nothing is divided, nothing is read as a number with a fraction, no clock is read, and it draws nothing;
// fails_when=the source of `web/src/amounts.ts`, its comments and its one pattern aside, holds a stroke, as a division does, `parseFloat`, a calendar object, a colour or a way to set HTML, or holds more than the one pattern;
// no_claim=the source is read as text: a division or a float put together another way would not be seen.
test("the file that reads an amount divides nothing and reads no number with a fraction", () => {
  const code = source
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/^\s*\/\/.*$/gm, "");
  // The one pattern, a line of its own.
  const patterns = code.match(/^const AMOUNT = \/.*\/;$/gm) ?? [];
  expect(patterns).toHaveLength(1);
  const rest = code.replace(patterns[0] ?? "", "");
  // No stroke is left: no division, no other pattern and no comment.
  expect(rest).not.toContain("/");
  expect(rest).not.toMatch(/parseFloat|parseInt|toFixed|Math\./);
  expect(rest).not.toMatch(/\bDate\b|Intl\./);
  expect(rest).not.toMatch(/#[0-9a-f]{3,8}\b/i);
  expect(rest).not.toMatch(/\b(rgba?|hsla?)\s*\(/i);
  expect(rest).not.toMatch(/innerHTML|dangerouslySetInnerHTML|outerHTML/);
  expect(rest).not.toMatch(/\bimport\b/);
  // The scan sees what it looks for.
  expect("cents / 100").toContain("/");
  expect("parseFloat(text)").toMatch(/parseFloat/);
});
