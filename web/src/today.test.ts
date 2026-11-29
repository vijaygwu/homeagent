// The day a page asks with (docs/specs/v2-vendor-records.md, V2-25): the
// reader's own day, whether a text is a day, and the day of an address.
import { afterEach, expect, test, vi } from "vitest";
import billsSource from "./pages/Bills.tsx?raw";
import vendorSource from "./pages/Vendor.tsx?raw";
import vendorsSource from "./pages/Vendors.tsx?raw";
import { zoneForThisTest } from "./test/helpers";
import { readersDay } from "./times";
import { dayAsked, isDay, today } from "./today";
import todaySource from "./today.ts?raw";

// The last second of Dec 15, 2026 in Los Angeles, the zone the tests run
// in, and the second after it: eight hours behind UTC in winter.
const LAST_SECOND = "2026-12-16T07:59:59Z";
const FIRST_SECOND = "2026-12-16T08:00:00Z";

/** Sets the clock a calendar object reads, and nothing else of time. */
function clockAt(moment: string) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(moment));
}

afterEach(() => {
  vi.useRealTimers();
});

// protects=V2-25: a page asks with the day of the person's own clock in the person's own zone, so that a standing is told against the day the reader is in;
// fails_when=`today()` gives the UTC day, the day of another zone or a fixed day, is not the day `readersDay` gives, or is written otherwise than a day the server sends;
// no_claim=two moments around one midnight in two zones; the clock is set by the test, and a browser's own zone is not tried here.
test("today is the day of the reader's clock, in the reader's zone", () => {
  clockAt(LAST_SECOND);
  expect(readersDay()).toBe("2026-12-15");
  expect(today()).toBe("2026-12-15");
  clockAt(FIRST_SECOND);
  expect(readersDay()).toBe("2026-12-16");
  expect(today()).toBe("2026-12-16");

  // At that last second a reader in Kolkata is in the next day already.
  clockAt(LAST_SECOND);
  zoneForThisTest("Asia/Kolkata");
  expect(readersDay()).toBe("2026-12-16");
  expect(today()).toBe("2026-12-16");
  // And one in UTC too, while Los Angeles is still in the day before.
  zoneForThisTest("UTC");
  expect(today()).toBe("2026-12-16");
  zoneForThisTest("America/Los_Angeles");
  expect(today()).toBe("2026-12-15");

  // A day is written with a month and a day of two digits each.
  clockAt("2027-03-05T20:00:00Z");
  expect(today()).toBe("2027-03-05");
  expect(isDay(today())).toBe(true);
});

// protects=V2-25: a text is taken for a day only when the calendar holds it, with a year from 0001 to 9999, so that an address cannot ask the server for a day that is none;
// fails_when=a day the calendar does not hold is taken, a leap day is refused in a leap year or taken in another, the year 0000 is taken, or a text of another shape is;
// no_claim=the texts listed here; a day is told by arithmetic and by no calendar object.
test("a text is a day when the calendar holds it", () => {
  for (const text of [
    "2026-12-15",
    "2028-02-29",
    "2000-02-29",
    "2024-02-29",
    "0001-01-01",
    "9999-12-31",
    "2026-01-31",
    "2026-04-30",
  ]) {
    expect(isDay(text), text).toBe(true);
  }
  for (const text of [
    "2026-02-31",
    "2026-02-29",
    "1900-02-29",
    "2100-02-29",
    "2026-04-31",
    "2026-13-01",
    "2026-00-10",
    "2026-12-00",
    "2026-12-32",
    "0000-01-01",
    "2026-2-3",
    "26-02-03",
    "12026-02-03",
    "2026-12-15T00:00:00",
    " 2026-12-15",
    "2026-12-15 ",
    "2026/12/15",
    "",
    "today",
  ]) {
    expect(isDay(text), text).toBe(false);
  }
});

// protects=V2-25: a page asks with the day its address names when that is a day, and with the reader's own otherwise;
// fails_when=an `on` that is no day is asked for, a day of the address is passed over for today, or an address with no `on` asks with anything but today;
// no_claim=the address is given by the test.
test("the day asked is the address's on when it is a day, and today otherwise", () => {
  clockAt(LAST_SECOND);
  const asked = (search: string) => dayAsked(new URLSearchParams(search));
  expect(asked("on=2030-01-01")).toBe("2030-01-01");
  expect(asked("q=roof&on=2026-11-28&show=attention")).toBe("2026-11-28");
  expect(asked("on=9999-12-31")).toBe("9999-12-31");
  for (const search of [
    "",
    "q=roof",
    "on=",
    "on=2026-02-31",
    "on=today",
    "on=2026-2-3",
    "on=0000-01-01",
    "On=2030-01-01",
  ]) {
    expect(asked(search), search).toBe("2026-12-15");
  }
});

// protects=V2-25: the file that gives the day, and the three pages that ask with it, build no calendar object and read no clock of their own: the reader's day is read in one file, `times.tsx`;
// fails_when=`today.ts`, `Vendors.tsx`, `Vendor.tsx` or `Bills.tsx` names `Date`, `Intl` or a locale's formatter, or `today.ts` gets the day from anywhere but `readersDay`;
// no_claim=the files are read as text, comments among them; a calendar object built by another spelling would not be seen. That `times.tsx` is the one file of the screens that builds one is held by `times.test.tsx`.
test("today.ts and the three pages name no Date", () => {
  for (const [name, source] of [
    ["today.ts", todaySource],
    ["Vendors.tsx", vendorsSource],
    ["Vendor.tsx", vendorSource],
    ["Bills.tsx", billsSource],
  ] as const) {
    expect(source.length, name).toBeGreaterThan(1000);
    expect(source, name).not.toMatch(/\bDate\b/);
    expect(source, name).not.toMatch(/Intl|toLocale/);
  }
  expect(todaySource).toMatch(/import \{ readersDay \} from "\.\/times";/);
  expect(todaySource).toMatch(/return readersDay\(\);/);
  // Each of the three pages asks the one file for its day.
  expect(vendorsSource).toMatch(/from "\.\.\/today";/);
  expect(vendorSource).toMatch(/from "\.\.\/today";/);
  expect(billsSource).toMatch(/import \{ today \} from "\.\.\/today";/);
  // The check sees what it looks for.
  expect("const now = new Date();").toMatch(/\bDate\b/);
  expect("Date.now()").toMatch(/\bDate\b/);
});
