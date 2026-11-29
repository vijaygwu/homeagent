// The day a page asks with: the one place where the pages of the vendors'
// records get it (docs/specs/v2-vendor-records.md). The list of the
// vendors and a vendor's page ask with the day their address names, or
// with the reader's own; the Bills page asks with the reader's own and
// reads no day from its address.
//
// Nothing here builds a calendar object: the reader's day is read by
// `readersDay` of `web/src/times.tsx`, the one file of the screens that
// builds one, and a text is told to be a day by arithmetic. A test holds
// this file to that. A day a page shows in words is one the server sent,
// never one read here.
import { readersDay } from "./times";

/** The day of the person's own clock, in the person's own zone, written
 * as the server writes a day: the year, the month and the day. */
export function today(): string {
  return readersDay();
}

// Four digits, two digits and two digits, with a hyphen between.
const DAY = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/;

// How many days each month has, in a year with no leap day.
const DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

/** Whether a year has a leap day: every fourth, but of the hundreds only
 * every fourth. */
function hasLeapDay(year: number): boolean {
  return year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
}

/**
 * Whether a text is a day of the calendar, with a year from 0001 to 9999:
 * "2026-12-15" is one, and "2026-02-31" is none. The text is read as text,
 * and the month's length is worked out by arithmetic.
 */
export function isDay(text: string): boolean {
  const found = DAY.exec(text);
  if (found === null) {
    return false;
  }
  const year = Number(found[1]);
  const month = Number(found[2]);
  const day = Number(found[3]);
  if (year < 1 || month < 1 || month > 12 || day < 1) {
    return false;
  }
  const length =
    (DAYS_IN_MONTH[month - 1] ?? 0) + (month === 2 && hasLeapDay(year) ? 1 : 0);
  return day <= length;
}

/**
 * The day a page asks with: the `on` of its address when that is a day,
 * and the reader's own day otherwise.
 */
export function dayAsked(searchParams: URLSearchParams): string {
  const on = searchParams.get("on");
  return on !== null && isDay(on) ? on : today();
}
