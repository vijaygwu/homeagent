// The weekday of a day, for the form that records a finding
// (docs/specs/m4-7-1-inspections.md, "A photograph"): the line under the
// rule of trash containers says on which weekday the round was walked,
// beside the weekday the containers are collected on.
//
// A day arrives as text and is read as text. Nothing here builds a
// calendar object: the days from one day that is known to be a Monday are
// counted by `daysBetween` of `web/src/dates.ts`, and seven of them are a
// week.
import { daysBetween } from "../../dates";

// A day that is known to be a Monday: the first day of 2024.
const A_MONDAY = "2024-01-01";

/**
 * The weekday of a day, as the server counts it for the day trash is
 * collected: 0 for Monday to 6 for Sunday. "2025-02-12" is 2, a Wednesday.
 * Null for a text that is not written as a day.
 *
 * A day before the Monday counts back from it: the day before it is 6, a
 * Sunday.
 */
export function weekdayOf(day: string): number | null {
  const days = daysBetween(A_MONDAY, day);
  if (days === null) {
    return null;
  }
  // The remainder of a number below zero is below zero or nothing.
  return ((days % 7) + 7) % 7;
}
