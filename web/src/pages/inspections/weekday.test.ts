// The weekday of a day (docs/specs/m4-7-1-inspections.md, "A
// photograph"): the form that records a finding says on which weekday a
// round was walked, beside the weekday trash is collected on.
import { expect, test } from "vitest";
import { weekdayOf } from "./weekday";

type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};

// protects=the line a person reads under the rule of trash containers names the right weekday of the round, as the server counts a weekday: 0 for Monday to 6 for Sunday; a round walked on the pickup day or the day before it is one whose picture may show containers a rule lets stand out, so a weekday that is off by one misleads the person who records a finding;
// fails_when=a day of a week is given another number than its place from Monday, a day before 2024 counts forward or is given a number below zero, a leap day is skipped or a year of the hundreds that has none is given one, or a text that is no day is given a weekday;
// no_claim=the weekdays are written out here from a calendar, a week of 2024 and days of other years among them; a text of the shape of a day that the calendar does not hold, 2025-02-31, is counted on as `daysBetween` counts it, and the server sends none.
test("the weekday of a day is its place from Monday, before 2024 and in a leap year too", () => {
  // One week, Monday first.
  expect(
    [
      "2024-01-01",
      "2024-01-02",
      "2024-01-03",
      "2024-01-04",
      "2024-01-05",
      "2024-01-06",
      "2024-01-07",
    ].map(weekdayOf),
  ).toEqual([0, 1, 2, 3, 4, 5, 6]);
  // And the Monday after it.
  expect(weekdayOf("2024-01-08")).toBe(0);

  const days: [string, number, string][] = [
    // The two rounds of the world: both Wednesdays.
    ["2025-02-12", 2, "Wednesday"],
    ["2025-03-12", 2, "Wednesday"],
    // The days round them, and the day a round of the browser file is of.
    ["2025-02-10", 0, "Monday"],
    ["2025-02-11", 1, "Tuesday"],
    ["2025-04-07", 0, "Monday"],
    // Before the Monday the count starts from.
    ["2023-12-31", 6, "Sunday"],
    ["2023-12-25", 0, "Monday"],
    ["2000-01-01", 5, "Saturday"],
    ["1999-12-31", 4, "Friday"],
    // A leap day, and the days beside it.
    ["2024-02-28", 2, "Wednesday"],
    ["2024-02-29", 3, "Thursday"],
    ["2024-03-01", 4, "Friday"],
    // A year of the hundreds with no leap day, on both sides of the count.
    ["1900-01-01", 0, "Monday"],
    ["2100-03-01", 0, "Monday"],
    // Later days.
    ["2026-11-30", 0, "Monday"],
    ["2026-12-01", 1, "Tuesday"],
  ];
  for (const [day, weekday, name] of days) {
    expect(weekdayOf(day), `${day} is a ${name}`).toBe(weekday);
  }

  // A text that is no day has no weekday.
  for (const text of [
    "",
    "2025-2-12",
    "Feb 12, 2025",
    "2025-13-01",
    "20250212",
    "2025-02-12T00:00:00Z",
    " 2025-02-12",
  ]) {
    expect(weekdayOf(text), text).toBeNull();
  }
});

// protects=look rule 12: no file of the screens but `times.tsx` builds a calendar object, so that no zone of a browser can move a round's day to the weekday before it; the weekday is counted from the day's text;
// fails_when=`weekday.ts` holds `new Date`, `Date.` or `Intl`, in code or in a comment, no longer counts by `daysBetween`, or no longer names the Monday it counts from;
// no_claim=the file is read as text: a calendar object built by another spelling would not be seen. `times.test.tsx` holds the same for every file of the screens.
test("the weekday is counted from the day's text, with no calendar object", () => {
  const source = node.process
    .getBuiltinModule("node:fs")
    .readFileSync(
      `${node.process.cwd()}/src/pages/inspections/weekday.ts`,
      "utf8",
    );
  for (const clock of ["new Date", "Date.", "Intl", "today("]) {
    expect(source.includes(clock), clock).toBe(false);
  }
  expect(source).toMatch(/\bdaysBetween\(/);
  expect(source).toContain('"2024-01-01"');
  // The scan sees what it looks for.
  expect("const now = new Date();".includes("new Date")).toBe(true);
});
