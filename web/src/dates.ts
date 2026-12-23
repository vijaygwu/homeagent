// A day and a month in words: the one place for both
// (docs/specs/u2-bills-and-trial-balance.md). The Bills page, the Trial
// balance page, the Bank reconciliation page and the Statements page write
// every day and every month through this file.
//
// Both arrive as text and are read as text. Nothing here builds a calendar
// object, so that no time zone of a browser can move a day or a month. A
// test holds this file to that.
import { monthInWords } from "./pages/packetText";

// A month in words is the function the board packets have, and is not
// written a second time: it writes the month's whole name and the year.
export { monthInWords };

// Four digits, a month from 01 to 12 and a day from 01 to 31.
const DAY = /^([0-9]{4})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$/;

/**
 * A day in words: "2025-02-26" is "Feb 26, 2025". The first three letters
 * of the month's name, the day with no leading zero, a comma, the year. A
 * text that is not written as such a day is returned as it is.
 */
export function dayInWords(day: string): string {
  const found = DAY.exec(day);
  if (found === null) {
    return day;
  }
  const [, year = "", month = "", date = ""] = found;
  // The month's name is the one a month in words has.
  const name = monthInWords(`${year}-${month}`).slice(0, 3);
  return `${name} ${date.replace(/^0/, "")}, ${year}`;
}

/**
 * A fiscal year in words: "2025" where it begins with the calendar year,
 * and otherwise its first and last month, "July 2025 to June 2026". The
 * owner's page of where the assessments go and the Reserve plan page both
 * write a year by it.
 */
export function yearInWords(year: {
  first_month: string;
  last_month: string;
}): string {
  const [number = "", month = ""] = year.first_month.split("-");
  return month === "01"
    ? number
    : `${monthInWords(year.first_month)} to ${monthInWords(year.last_month)}`;
}

// --- The money pages (docs/specs/u6-money-pages.md) --------------------------

/**
 * A day in full, for a line that says what day a statement is of: the
 * month's whole name, the day with no leading zero, a comma, the year, so
 * that the day 28 of month 02 of 2025 is written as a statement's heading
 * writes it. The name is the one a month in words has, with its year cut
 * off. A text `dayInWords` would return as it is, is returned as it is.
 *
 * It stands on a line that begins "As of" and nowhere else: every other
 * day of the pages is written by `dayInWords`.
 */
export function dayInFull(day: string): string {
  const found = DAY.exec(day);
  if (found === null) {
    return day;
  }
  const [, year = "", month = "", date = ""] = found;
  // A month in words ends in a space and the year: what stands before
  // them is the month's whole name.
  const name = monthInWords(`${year}-${month}`).slice(0, -(year.length + 1));
  return `${name} ${date.replace(/^0/, "")}, ${year}`;
}

// How many days of a year stand before the first of each month, in a year
// with no leap day.
const DAYS_BEFORE_MONTH = [
  0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334,
];

/** Whether a year has a leap day: every fourth, but of the hundreds only
 * every fourth. */
function hasLeapDay(year: number): boolean {
  return year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
}

/**
 * The number of a day, counted on from one fixed day, the same for every
 * day: the days of the years before it, their leap days, the days of its
 * year's months before it, and its own number in its month. Whole numbers
 * throughout.
 */
function dayNumber(year: number, month: number, date: number): number {
  const before = year - 1;
  const leapDays =
    Math.floor(before / 4) -
    Math.floor(before / 100) +
    Math.floor(before / 400);
  const inYear =
    (DAYS_BEFORE_MONTH[month - 1] ?? 0) +
    (month > 2 && hasLeapDay(year) ? 1 : 0);
  return before * 365 + leapDays + inYear + date;
}

/**
 * The whole days from one day to another, from their texts alone: from
 * 2025-02-20 to 2025-02-28 it is 8, and 0 from a day to itself. Where the
 * second day is the earlier it is below zero: from 2025-02-01 to
 * 2025-01-31 it is -1. Null where either text is not written as a day.
 *
 * A text the pattern of `dayInWords` takes is a day here: whether the
 * calendar holds it is not asked, and the server sends no other.
 */
export function daysBetween(first: string, second: string): number | null {
  const from = DAY.exec(first);
  const to = DAY.exec(second);
  if (from === null || to === null) {
    return null;
  }
  const numberOf = (found: RegExpExecArray) =>
    dayNumber(Number(found[1]), Number(found[2]), Number(found[3]));
  return numberOf(to) - numberOf(from);
}

/**
 * A bill's terms in words (docs/specs/w1-when-it-is-due.md), from the
 * whole days from its invoice day to its due day, which `daysBetween`
 * gives, and from whether that due day is stored for the bill or is the
 * default: "Net 15" for a stored day of fifteen days and "Due on receipt"
 * for one of none. A day nobody gave says so: the same words, a comma and
 * "the default", as in "Net 30, the default". Those two words are written
 * here and nowhere else. Null where the days are below zero or are not
 * known: the page then writes no terms.
 *
 * The number is counted from the two days and is written in no page, so a
 * changed setting of the server changes the words.
 */
export function termsInWords(
  days: number | null,
  stored: boolean,
): string | null {
  if (days === null || !(days >= 0)) {
    return null;
  }
  const terms = days === 0 ? "Due on receipt" : `Net ${days}`;
  return stored ? terms : `${terms}, the default`;
}
