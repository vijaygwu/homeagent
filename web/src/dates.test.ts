// A day and a month in words (docs/specs/u2-bills-and-trial-balance.md,
// U2-10).
import { expect, test } from "vitest";
import { dayInWords, monthInWords } from "./dates";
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
