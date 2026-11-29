// The one place that writes a file's bytes
// (docs/specs/b1-the-boards-monthly-list.md): a table of the screens that
// can be taken away is written here as comma-separated values, and by
// nothing else. `web/src/download.ts` hands the bytes to the browser.
//
// A file is data. A cell is one of four things, and the table says which: a
// text, an amount in cents, a day as stored, or nothing. No table hands
// this file an amount or a day as a text of its own making. Nothing here
// builds a calendar object or reads a clock.

/** One cell of a file. */
export type Cell =
  | { is: "text"; text: string }
  | { is: "amount"; cents: number }
  | { is: "day"; day: string }
  | { is: "nothing" };

/** A text, written as it is. */
export function text(value: string): Cell {
  return { is: "text", text: value };
}

/** An amount, in whole cents. */
export function amount(cents: number): Cell {
  return { is: "amount", cents };
}

/** A day as stored: the year, the month and the day. */
export function day(value: string): Cell {
  return { is: "day", day: value };
}

/** Nothing: an empty field. */
export const NOTHING: Cell = { is: "nothing" };

/** The reports a file is made of, by the word its name holds. */
export type Report =
  | "trial-balance"
  | "balance-sheet"
  | "income-statement"
  | "owners-balances-by-age"
  | "vendors-bills-by-age"
  | "check-register"
  | "general-ledger";

// What a sheet may read as the beginning of a formula.
const LIKE_A_FORMULA = /^[=+\-@\t\r]/;

// What makes a field stand between double quotes.
const NEEDS_QUOTES = /[",\r\n]/;

// Four digits, a month from 01 to 12 and a day from 01 to 31, as
// `web/src/dates.ts` reads a day.
const DAY = /^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$/;

/**
 * A text as a field. One that begins with `=`, `+`, `-`, `@`, a tab or a
 * carriage return gets one apostrophe before it, so that a sheet does not
 * read a memo or a vendor's name as a formula. A field that holds a comma,
 * a double quote, a carriage return or a line feed stands between double
 * quotes, with a double quote inside it written twice. No other field is
 * quoted.
 */
function textField(value: string): string {
  const safe = LIKE_A_FORMULA.test(value) ? `'${value}` : value;
  return NEEDS_QUOTES.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
}

/**
 * An amount as a field: a plain number with two decimals and a minus sign
 * for a negative, with no thousands separator, no parentheses and no sign
 * of a currency. The digits are taken from the integer's own decimal form,
 * with no division and no rounding. A number a browser does not hold
 * exactly is refused.
 */
function amountField(cents: number): string {
  if (!Number.isSafeInteger(cents)) {
    throw new RangeError(`not a whole number of cents: ${cents}`);
  }
  // At least three digits, so that 5 cents reads "0.05".
  const digits = String(cents < 0 ? -cents : cents).padStart(3, "0");
  return `${cents < 0 ? "-" : ""}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/** A day as a field: as it is stored. A text of another form is refused. */
function dayField(value: string): string {
  if (!DAY.test(value)) {
    throw new RangeError(`not a day: ${value}`);
  }
  return value;
}

function field(cell: Cell): string {
  if (cell.is === "text") {
    return textField(cell.text);
  }
  if (cell.is === "amount") {
    return amountField(cell.cents);
  }
  if (cell.is === "day") {
    return dayField(cell.day);
  }
  return "";
}

/**
 * The file: a header row of the columns' names, each written as a text is,
 * then one row for each row given, in order. Every row holds as many fields
 * as the header, or the file is refused. Fields are parted by a comma, and
 * each row ends with a carriage return and a line feed, the last one too.
 * The text is UTF-8, and no mark stands before the first header.
 */
export function csvBytes(
  columns: string[],
  rows: Cell[][],
): Uint8Array<ArrayBuffer> {
  const lines = [columns.map(textField).join(",")];
  for (const row of rows) {
    if (row.length !== columns.length) {
      throw new RangeError(
        `a row of ${row.length} fields under ${columns.length} columns`,
      );
    }
    lines.push(row.map(field).join(","));
  }
  return new TextEncoder().encode(lines.map((line) => `${line}\r\n`).join(""));
}

/**
 * A file's name: the association's name, the report and the month, joined
 * by hyphens. Of the association's name the letters `a` to `z`, in lower
 * case, and the digits are kept, and every run of other characters is one
 * hyphen, with none at either end; a name of which nothing is left is
 * `association`. The month is the period's label. The name holds no day of
 * today.
 */
export function csvName(
  association: string,
  report: Report,
  period: string,
): string {
  const kept = association
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return `${kept === "" ? "association" : kept}-${report}-${period}.csv`;
}
