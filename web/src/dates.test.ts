// A day and a month in words (docs/specs/u2-bills-and-trial-balance.md,
// U2-10).
import { expect, test } from "vitest";
import {
  dayInFull,
  dayInWords,
  daysBetween,
  monthInWords,
  termsInWords,
  yearInWords,
} from "./dates";
import datesSource from "./dates.ts?raw";
import { monthInWords as packetMonthInWords } from "./pages/packetText";

// protects=U2-10: a day is written in words as "Feb 26, 2025", from its text alone, so that no time zone of a browser can move it, and a month in words is the one function the board packets have;
// fails_when=a day keeps its leading zero, a month's three letters are not the first three of what monthInWords writes, a text that is no day is changed, the file builds a calendar object, or monthInWords is written a second time;
// no_claim=whether a day exists in its month is not checked: "2025-02-31" is written in words as it stands.
test("a day is written in words, and what is no day is left as it is", () => {
  expect(dayInWords("2025-02-26")).toBe("Feb 26, 2025");
  expect(dayInWords("2025-02-06")).toBe("Feb 6, 2025");
  expect(dayInWords("2025-01-20")).toBe("Jan 20, 2025");
  expect(dayInWords("2099-12-31")).toBe("Dec 31, 2099");
  expect(dayInWords("2025-03-10")).toBe("Mar 10, 2025");
  expect(dayInWords("2025-10-01")).toBe("Oct 1, 2025");

  // Each of the twelve months: a day begins with the first three letters
  // of what a month in words is.
  for (let month = 1; month <= 12; month += 1) {
    const label = `2025-${String(month).padStart(2, "0")}`;
    const words = monthInWords(label);
    expect(words).toMatch(/^[A-Z][a-z]+ 2025$/);
    expect(dayInWords(`${label}-09`)).toBe(`${words.slice(0, 3)} 9, 2025`);
    expect(dayInWords(`${label}-28`)).toBe(`${words.slice(0, 3)} 28, 2025`);
  }

  // What is not four digits, a month from 01 to 12 and a day from 01 to
  // 31 comes back as it is.
  for (const text of [
    "2025-13-01",
    "2025-00-10",
    "2025-02-00",
    "2025-02-32",
    "2025-2-6",
    "25-02-06",
    "2025-02-06T00:00:00",
    " 2025-02-06",
    "2025-02",
    "February 6",
    "",
  ]) {
    expect(dayInWords(text), text).toBe(text);
  }
});

// protects=U2-10: the file reads text and builds no calendar object, and a month in words is the packets' own function, exported from here and not written again;
// fails_when=the file names `Date`, `Intl` or a locale's formatter, holds a list of months of its own, or exports another function under the name monthInWords;
// no_claim=the file is read as text.
test("dates.ts names no Date, and its monthInWords is the packets' function", () => {
  expect(datesSource).toContain("dayInWords");
  expect(datesSource).not.toMatch(/\bDate\b/);
  expect(datesSource).not.toMatch(/Intl|toLocale/);
  // No month's name is written in it: the names are the packets'.
  expect(datesSource).not.toMatch(/January|February|December/);
  expect(monthInWords).toBe(packetMonthInWords);
  expect(monthInWords("2025-02")).toBe("February 2025");
});

// --- The money pages (docs/specs/u6-money-pages.md, U6-2) --------------------

// protects=U6-2: the day a statement is of is written in full, as a statement's heading writes it: the month's whole name, the day with no leading zero, a comma and the year, from the day's text alone, with the name a month in words has;
// fails_when=the month's name is cut to three letters or is not the one monthInWords writes, the day keeps its leading zero, the year or the comma is missing, or a text that is no day is changed;
// no_claim=whether a day exists in its month is not checked, as for a day in words; where the full form stands on a page is each page's own test.
test("a day in full has the month's whole name, and what is no day is left as it is", () => {
  expect(dayInFull("2025-02-28")).toBe("February 28, 2025");
  expect(dayInFull("2025-02-06")).toBe("February 6, 2025");
  expect(dayInFull("2025-01-31")).toBe("January 31, 2025");
  expect(dayInFull("2099-12-01")).toBe("December 1, 2099");
  expect(dayInFull("2025-05-10")).toBe("May 10, 2025");
  expect(dayInFull("2025-09-30")).toBe("September 30, 2025");

  // Each of the twelve months: a day in full begins with the name a month
  // in words has, whole, and a day in words with its first three letters.
  for (let month = 1; month <= 12; month += 1) {
    const label = `2025-${String(month).padStart(2, "0")}`;
    const words = monthInWords(label);
    expect(words).toMatch(/^[A-Z][a-z]+ 2025$/);
    const name = words.replace(/ 2025$/, "");
    expect(dayInFull(`${label}-09`)).toBe(`${name} 9, 2025`);
    expect(dayInFull(`${label}-28`)).toBe(`${name} 28, 2025`);
    expect(dayInFull(`${label}-28`).startsWith(`${name} `)).toBe(true);
    expect(dayInWords(`${label}-28`).slice(0, 3)).toBe(name.slice(0, 3));
  }

  // What `dayInWords` returns as it is, this returns as it is.
  for (const text of [
    "2025-13-01",
    "2025-00-10",
    "2025-02-00",
    "2025-02-32",
    "2025-2-6",
    "25-02-06",
    "2025-02-06T00:00:00",
    " 2025-02-06",
    "2025-02",
    "February 6",
    "",
  ]) {
    expect(dayInWords(text), text).toBe(text);
    expect(dayInFull(text), text).toBe(text);
  }
});

// protects=U6-2: how long an item has waited is the whole days from its day to the month's last, worked out from the two texts with whole numbers, in a leap year and out of one, across a month's and a year's end, and below zero where the second day is the earlier;
// fails_when=a day is counted twice or not at all, every year is given a leap day or none is, a year of the hundreds that is no leap year is given one or the year 2000 is given none, the count has the wrong sign, or a text that is no day is counted as one;
// no_claim=the days are the calendar's own, without a time zone: no time of day is read, and whether the calendar holds a day the pattern takes is not asked.
test("the days between two days are counted from their texts", () => {
  // A day to itself, and within a month.
  expect(daysBetween("2025-02-28", "2025-02-28")).toBe(0);
  expect(daysBetween("2025-02-20", "2025-02-28")).toBe(8);
  expect(daysBetween("2025-01-30", "2025-01-31")).toBe(1);
  // Across the end of a month of February: a leap year has a day more.
  expect(daysBetween("2024-02-28", "2024-03-01")).toBe(2);
  expect(daysBetween("2025-02-28", "2025-03-01")).toBe(1);
  // Of the hundreds only every fourth is a leap year.
  expect(daysBetween("2000-02-28", "2000-03-01")).toBe(2);
  expect(daysBetween("2100-02-28", "2100-03-01")).toBe(1);
  // Across a year's end, and a whole year with and without a leap day.
  expect(daysBetween("2025-12-31", "2026-01-01")).toBe(1);
  expect(daysBetween("2025-01-01", "2026-01-01")).toBe(365);
  expect(daysBetween("2024-01-01", "2025-01-01")).toBe(366);
  // Each month's length, in a year with no leap day: from the first of a
  // month to the first of the next.
  const lengths = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  for (let month = 1; month <= 12; month += 1) {
    const first = `2025-${String(month).padStart(2, "0")}-01`;
    const next =
      month === 12
        ? "2026-01-01"
        : `2025-${String(month + 1).padStart(2, "0")}-01`;
    expect(daysBetween(first, next), first).toBe(lengths[month - 1]);
  }
  // The second day the earlier: below zero.
  expect(daysBetween("2025-02-01", "2025-01-31")).toBe(-1);
  expect(daysBetween("2025-02-28", "2025-02-20")).toBe(-8);
  expect(daysBetween("2026-01-01", "2025-12-31")).toBe(-1);

  // A text the pattern of `dayInWords` refuses is no day, on either side.
  for (const text of [
    "2025-13-01",
    "2025-02-00",
    "2025-02-32",
    "2025-2-6",
    "2025-02-06T00:00:00",
    "2025-02",
    "",
  ]) {
    expect(daysBetween(text, "2025-02-28"), text).toBeNull();
    expect(daysBetween("2025-02-28", text), text).toBeNull();
  }
});

// --- When it is due (docs/specs/w1-when-it-is-due.md, W1-28) ------------------

// protects=W1-28: a bill's terms are written from the days from its invoice day to its due day and from whether that day is stored: "Net 15" and "Due on receipt" for a stored day, the same words with ", the default" for a day nobody gave, and nothing where the days are below zero or not known; the days are those `daysBetween` counts from the two texts;
// fails_when=", the default" is left off an assumed day or written on a stored one, every bill reads "Net 30, the default" whatever its days, a stored day of no days reads "Net 0", a number below zero or a null is given words, or the file comes to build a calendar object;
// no_claim=which bills hold a stored day is the server's; where the words stand on a page is each page's own test; a number that is no whole number is not handed in by any page.
test("a bill's terms are written from its days and from whether its day is stored", () => {
  // A stored day: the number of days, and for none "Due on receipt".
  expect(termsInWords(30, true)).toBe("Net 30");
  expect(termsInWords(15, true)).toBe("Net 15");
  expect(termsInWords(1, true)).toBe("Net 1");
  expect(termsInWords(0, true)).toBe("Due on receipt");

  // A day that is assumed says so: the words a stored day of that many
  // days has, a comma and "the default".
  expect(termsInWords(30, false)).toBe("Net 30, the default");
  expect(termsInWords(45, false)).toBe("Net 45, the default");
  expect(termsInWords(0, false)).toBe("Due on receipt, the default");

  // A stored day never says "the default", whatever its days, and an
  // assumed one always does.
  for (const days of [0, 1, 15, 29, 30, 31, 45, 365]) {
    expect(termsInWords(days, true), String(days)).not.toContain("default");
    expect(termsInWords(days, false), String(days)).toBe(
      `${termsInWords(days, true)}, the default`,
    );
  }
  // The number written is the number handed in, and no other.
  expect(termsInWords(29, false)).toBe("Net 29, the default");
  expect(termsInWords(31, true)).toBe("Net 31");

  // Below zero, and null, which is what `daysBetween` gives a text that
  // is no day: no words at all, stored or assumed.
  for (const stored of [true, false]) {
    expect(termsInWords(-1, stored)).toBeNull();
    expect(termsInWords(-30, stored)).toBeNull();
    expect(termsInWords(null, stored)).toBeNull();
    expect(termsInWords(daysBetween("2025-02-31x", "2025-03-01"), stored)).toBe(
      null,
    );
    expect(termsInWords(daysBetween("2025-03-01", ""), stored)).toBeNull();
  }

  // The days a page hands in are those `daysBetween` counts from a bill's
  // two days: across a month's end, and across a leap day.
  expect(termsInWords(daysBetween("2025-01-20", "2025-02-19"), false)).toBe(
    "Net 30, the default",
  );
  expect(termsInWords(daysBetween("2025-01-20", "2025-02-04"), true)).toBe(
    "Net 15",
  );
  // February 2024 has 29 days: thirty days from Feb 15 end on Mar 16.
  expect(termsInWords(daysBetween("2024-02-15", "2024-03-16"), false)).toBe(
    "Net 30, the default",
  );
  // And 2025 has none: thirty days from Feb 15 end on Mar 17.
  expect(termsInWords(daysBetween("2025-02-15", "2025-03-17"), true)).toBe(
    "Net 30",
  );
  expect(termsInWords(daysBetween("2025-03-10", "2025-03-10"), true)).toBe(
    "Due on receipt",
  );
  // A due day before the invoice day has no terms.
  expect(termsInWords(daysBetween("2025-03-10", "2025-03-09"), true)).toBe(
    null,
  );

  // The file still reads text alone.
  expect(datesSource).toContain("termsInWords");
  expect(datesSource).not.toMatch(/\bDate\b/);
  expect(datesSource).not.toMatch(/Intl|toLocale/);
});

// --- A fiscal year in words (docs/specs/f1-reserve-fund-planner.md) ----------

// protects=a fiscal year reads alike on the owner's page of the assessments and on the Reserve plan page: by its number where it runs from January, and by its first and last month otherwise, from the two texts alone;
// fails_when=a year from January is written with its months, another is written by its number, or a month is printed as stored;
// no_claim=the rest of a year is the Reserve plan page's own words.
test("a fiscal year is its number from January, and its two months otherwise", () => {
  expect(yearInWords({ first_month: "2025-01", last_month: "2025-12" })).toBe(
    "2025",
  );
  expect(yearInWords({ first_month: "2025-07", last_month: "2026-06" })).toBe(
    "July 2025 to June 2026",
  );
});
