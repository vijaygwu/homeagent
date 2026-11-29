// A time of day in words (docs/specs/u3-one-set-of-words.md, U3-15, U3-16
// and the first sentence of U3-17): what `times.tsx` writes in four zones,
// character for character, and that it is the one file of the screens that
// builds a calendar object.
import { render } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { dayInWords } from "./dates";
import { zoneForThisTest } from "./test/helpers";
import { Time, timeInWords, utcTitle } from "./times";

/**
 * The files of the screens, read from the disk. The tests run in Node,
 * whose types the screens do not have, so the functions used are described
 * here, as the style sheet's test describes its own. Vitest runs in `web/`.
 */
type Entry = { name: string; isDirectory(): boolean };
type FileSystem = {
  readFileSync(path: string, encoding: "utf8"): string;
  readdirSync(path: string, options: { withFileTypes: true }): Entry[];
};
const node = globalThis as unknown as {
  process: {
    cwd(): string;
    env: Record<string, string | undefined>;
    getBuiltinModule(name: "node:fs"): FileSystem;
  };
};
const files = node.process.getBuiltinModule("node:fs");
const WEB = node.process.cwd();

function read(path: string): string {
  return files.readFileSync(`${WEB}/${path}`, "utf8");
}

/** Every file under a folder of `web/`, by its path from `web/`. */
function filesUnder(folder: string): string[] {
  return files
    .readdirSync(`${WEB}/${folder}`, { withFileTypes: true })
    .flatMap((entry) =>
      entry.isDirectory()
        ? filesUnder(`${folder}/${entry.name}`)
        : [`${folder}/${entry.name}`],
    );
}

const MOMENT = "2026-12-01T17:03:11.482913Z";

/** The zone a formatter with no zone named would write in, now. */
function zoneNow(): string {
  return new Intl.DateTimeFormat().resolvedOptions().timeZone;
}

// protects=a test of the screens reads a time as a reader in Los Angeles reads it, on any machine: the one line of `web/vite.config.ts` moves the zone of every test, and a test that needs another zone has it for its own length and no longer;
// fails_when=the config's line is gone or names another zone, the line does not move the zone of this Vitest, the helper does not move it, or a zone a test set is still there in the test after it;
// no_claim=one zone is not every zone: a test that would pass only in Los Angeles is caught by the browser file, which runs in two.
test("the tests of the screens run in the zone the config names", () => {
  expect(read("vite.config.ts")).toMatch(
    /\n {4}env: \{ TZ: "America\/Los_Angeles" \},\n/,
  );
  expect(node.process.env.TZ).toBe("America/Los_Angeles");
  expect(zoneNow()).toBe("America/Los_Angeles");
  // A time is written in it with no zone named anywhere.
  expect(timeInWords(MOMENT, true)).toBe("Dec 1, 2026, 9:03:11 AM PST");
});

test("a zone a test sets holds for that test", () => {
  zoneForThisTest("America/New_York");
  expect(zoneNow()).toBe("America/New_York");
  expect(timeInWords(MOMENT, true)).toBe("Dec 1, 2026, 12:03:11 PM EST");
  // A second zone in the same test.
  zoneForThisTest("UTC");
  expect(zoneNow()).toBe("UTC");
  expect(timeInWords(MOMENT, true)).toBe("Dec 1, 2026, 5:03:11 PM UTC");
});

test("and the run's zone is back in the test after it", () => {
  expect(node.process.env.TZ).toBe("America/Los_Angeles");
  expect(zoneNow()).toBe("America/Los_Angeles");
});

// protects=a time reads in the reader's own zone as the spec writes it: the day as every day is written, the hour from 1 to 12, the minutes, the seconds where asked for, AM or PM and the zone's short name, with a plain space wherever a space stands;
// fails_when=a time is written in UTC on its face, the zone's name is left off or is an offset where the zone has a name, the hour runs to 24 or has a leading zero, the seconds are dropped where asked for or kept where not, or the narrow space `Intl` writes before AM and PM is left in the text;
// no_claim=four zones are not every zone, and the names are those this Node's ICU has; a browser's own are read by the browser file.
test.each([
  ["America/Los_Angeles", "Dec 1, 2026, 9:03:11 AM PST"],
  ["America/New_York", "Dec 1, 2026, 12:03:11 PM EST"],
  ["UTC", "Dec 1, 2026, 5:03:11 PM UTC"],
  ["Asia/Kolkata", "Dec 1, 2026, 10:33:11 PM GMT+5:30"],
])("a time in %s reads %s, character for character", (zone, text) => {
  zoneForThisTest(zone);
  const written = timeInWords(MOMENT, true);
  expect(written).toBe(text);
  // Nothing outside the plain characters from a space to a tilde: no
  // narrow space, no other space that is not U+0020.
  expect(written).toMatch(/^[ -~]+$/);
  expect([...written].filter((character) => /\s/.test(character))).toEqual(
    Array(written.split(" ").length - 1).fill(" "),
  );
  // Without its seconds, the same time to the minute.
  const short = timeInWords(MOMENT, false);
  expect(short).toBe(text.replace(":11 ", " "));
  expect(short).toMatch(/^[ -~]+$/);
  // The title is the UTC value, whatever the zone.
  expect(utcTitle(MOMENT)).toBe("2026-12-01 17:03:11 UTC");
});

test("without its seconds a time reads to the minute", () => {
  expect(timeInWords(MOMENT, false)).toBe("Dec 1, 2026, 9:03 AM PST");
});

// protects=the day of a time is the reader's day, in summer and in winter: a time early in a UTC day is the day before in Los Angeles, and summer time has its own name;
// fails_when=the day is cut from the stored text, the zone's name is the winter's all year, or midnight and noon read "0:00" or "24:00";
// no_claim=the rules of a zone are ICU's own; a year whose rules change is not tried.
test("the day is the reader's, summer has its name, and midnight and noon read 12", () => {
  expect(timeInWords("2026-07-01T03:30:00.000000Z", true)).toBe(
    "Jun 30, 2026, 8:30:00 PM PDT",
  );
  expect(utcTitle("2026-07-01T03:30:00.000000Z")).toBe(
    "2026-07-01 03:30:00 UTC",
  );
  // Midnight and noon in Los Angeles, in winter.
  expect(timeInWords("2026-12-01T08:00:00Z", true)).toBe(
    "Dec 1, 2026, 12:00:00 AM PST",
  );
  expect(timeInWords("2026-12-01T20:00:00Z", true)).toBe(
    "Dec 1, 2026, 12:00:00 PM PST",
  );
  // And in UTC, where the reader's day is the stored one.
  zoneForThisTest("UTC");
  expect(timeInWords("2026-12-01T00:00:00Z", true)).toBe(
    "Dec 1, 2026, 12:00:00 AM UTC",
  );
  expect(timeInWords("2026-12-01T12:00:00Z", true)).toBe(
    "Dec 1, 2026, 12:00:00 PM UTC",
  );
});

// protects=a time's day is written by the one function every day is written by, for the reader's day, in each of the twelve months;
// fails_when=`times.tsx` writes a month's name of its own, or writes the stored day where the reader's is the day before;
// no_claim=the reader's days are written out here for one year and one zone.
test("in each of the twelve months the day's part is what dayInWords writes for the reader's day", () => {
  // Three in the morning of the first of a month in UTC is the evening of
  // the last day of the month before in Los Angeles.
  const readersDay: [string, string][] = [
    ["2026-01-01T03:00:00Z", "2025-12-31"],
    ["2026-02-01T03:00:00Z", "2026-01-31"],
    ["2026-03-01T03:00:00Z", "2026-02-28"],
    ["2026-04-01T03:00:00Z", "2026-03-31"],
    ["2026-05-01T03:00:00Z", "2026-04-30"],
    ["2026-06-01T03:00:00Z", "2026-05-31"],
    ["2026-07-01T03:00:00Z", "2026-06-30"],
    ["2026-08-01T03:00:00Z", "2026-07-31"],
    ["2026-09-01T03:00:00Z", "2026-08-31"],
    ["2026-10-01T03:00:00Z", "2026-09-30"],
    ["2026-11-01T03:00:00Z", "2026-10-31"],
    ["2026-12-01T03:00:00Z", "2026-11-30"],
  ];
  const months = new Set<string>();
  for (const [moment, day] of readersDay) {
    const written = timeInWords(moment, true);
    const words = dayInWords(day);
    // A day in words is no stored day.
    expect(words).not.toBe(day);
    expect(written.startsWith(`${words}, `), `${moment}: ${written}`).toBe(
      true,
    );
    months.add(words.slice(0, 3));
  }
  expect(months.size).toBe(12);
});

// protects=a time stands in a `time` element that keeps the value the server sent and says the exact UTC value to a pointer, and a text that is no time is shown as it came;
// fails_when=the element has no `datetime` or another than the value sent, the title holds the reader's time or is worked out through a calendar object, or a text that is no time is rewritten, given a title or put in a `time` element;
// no_claim=a `title` is shown to a pointer only; that is a known limit of the piece.
test("a time stands in a time element with its UTC value as its title, and what is no time is left", () => {
  const drawn = render(
    <p>
      <Time value={MOMENT} seconds />
    </p>,
  );
  const element = drawn.container.querySelector("time");
  expect(element?.getAttribute("datetime")).toBe(MOMENT);
  expect(element?.getAttribute("title")).toBe("2026-12-01 17:03:11 UTC");
  expect(element?.textContent).toBe("Dec 1, 2026, 9:03:11 AM PST");
  drawn.unmount();

  // To the minute, unless the seconds are asked for.
  const short = render(<Time value={MOMENT} />);
  expect(short.container.textContent).toBe("Dec 1, 2026, 9:03 AM PST");
  short.unmount();

  // The title is the text's own UTC value in another zone too.
  zoneForThisTest("Asia/Kolkata");
  const far = render(<Time value="2026-12-01T20:15:00Z" seconds />);
  const farElement = far.container.querySelector("time");
  expect(farElement?.textContent).toBe("Dec 2, 2026, 1:45:00 AM GMT+5:30");
  expect(farElement?.getAttribute("title")).toBe("2026-12-01 20:15:00 UTC");
  far.unmount();

  for (const text of [
    "yesterday",
    "",
    "2026-12-01",
    "2026-12-01 17:03:11 UTC",
    "2026-12-01T17:03:11",
    "2026-12-01T17:03:11+05:30",
    "2026-13-41T25:61:61Z",
  ]) {
    expect(timeInWords(text, true), text).toBe(text);
    expect(timeInWords(text, false), text).toBe(text);
    expect(utcTitle(text), text).toBeUndefined();
    const left = render(<Time value={text} seconds />);
    expect(left.container.querySelector("time"), text).toBeNull();
    expect(left.container.querySelector("[title]"), text).toBeNull();
    expect(left.container.textContent, text).toBe(text);
    left.unmount();
  }
});

// protects=the words of a time are those of `en-US` whatever language the browser has, so that a time reads the same to every reader of a zone;
// fails_when=the formatter is made with the browser's language, by `navigator.language` or by no language at all: in German the zone of Los Angeles is "GMT-8" and no "PST";
// no_claim=the browser's language is stubbed here in the two ways a page can come to it; a real browser set to German is the browser file's.
test("with the browser's language German, each text is the same", () => {
  // A formatter made with no language takes the browser's: German, here.
  const Real = Intl.DateTimeFormat;
  // A function and no arrow: the page makes its formatter with `new`.
  function German(
    locales?: Intl.LocalesArgument,
    options?: Intl.DateTimeFormatOptions,
  ) {
    return new Real(locales ?? "de-DE", options);
  }
  vi.spyOn(Intl, "DateTimeFormat").mockImplementation(
    German as unknown as typeof Intl.DateTimeFormat,
  );
  vi.spyOn(navigator, "language", "get").mockReturnValue("de-DE");
  vi.spyOn(navigator, "languages", "get").mockReturnValue(["de-DE", "de"]);
  // The stub stands: a formatter of the browser's own language is German.
  expect(
    new Intl.DateTimeFormat(undefined, {
      timeZoneName: "short",
      timeZone: "America/Los_Angeles",
    })
      .formatToParts(0)
      .find((part) => part.type === "timeZoneName")?.value,
  ).toBe("GMT-8");

  expect(timeInWords(MOMENT, true)).toBe("Dec 1, 2026, 9:03:11 AM PST");
  expect(timeInWords(MOMENT, false)).toBe("Dec 1, 2026, 9:03 AM PST");
  expect(timeInWords("2026-07-01T03:30:00.000000Z", true)).toBe(
    "Jun 30, 2026, 8:30:00 PM PDT",
  );
  for (const [zone, text] of [
    ["America/New_York", "Dec 1, 2026, 12:03:11 PM EST"],
    ["UTC", "Dec 1, 2026, 5:03:11 PM UTC"],
    ["Asia/Kolkata", "Dec 1, 2026, 10:33:11 PM GMT+5:30"],
  ] as const) {
    zoneForThisTest(zone);
    expect(timeInWords(MOMENT, true), zone).toBe(text);
  }
});

// protects=one file of the screens builds a calendar object, so that no page can move a day by a browser's zone, and no page cuts a stored time: a day is taken from a time by `utcDay` of `packetText.ts`, which is as it was;
// fails_when=a file of the screens other than `times.tsx`, a test apart, holds `new Date`, `Date.now` or `Intl.DateTimeFormat`; a page holds `.slice(0, 10)` or `.slice(11, 19)`; or `utcDay` does anything but take the first ten characters;
// no_claim=the files are read as text, comments among them; a calendar object built by another spelling would not be seen. That this piece changed neither `dates.ts` nor its test is read from the diff, and the progress file says so.
test("one file builds a calendar object, and no page cuts a time", () => {
  const sources = filesUnder("src").filter(
    (path) => !path.startsWith("src/test/") && !/\.test\./.test(path),
  );
  expect(sources.length).toBeGreaterThan(40);
  expect(sources).toContain("src/times.tsx");
  expect(sources).toContain("src/dates.ts");
  expect(sources).toContain("src/pages/packetText.ts");
  const builders = sources.filter((path) =>
    /new Date|Date\.now|Intl\.DateTimeFormat/.test(read(path)),
  );
  expect(builders).toEqual(["src/times.tsx"]);

  // `packetText.ts` is no page: it holds `utcDay`, the one cut. Every
  // page is read, the Bank page and the Statements page
  // (docs/specs/u6-money-pages.md) among them: the Bank page took the day
  // of a reconciliation with a cut of its own until the two pieces were
  // joined, and takes it with `utcDay` since.
  const notRead = ["src/pages/packetText.ts"];
  const pages = sources.filter(
    (path) => path.startsWith("src/pages/") && !notRead.includes(path),
  );
  expect(pages.length).toBeGreaterThan(15);
  expect(pages).toContain("src/pages/Bank.tsx");
  expect(pages).toContain("src/pages/Statements.tsx");
  expect(read("src/pages/Bank.tsx")).toContain(
    "utcDay(reconciliation.reconciled_at)",
  );
  const cutters = pages.filter((path) =>
    /\.slice\(\s*0,\s*10\s*\)|\.slice\(\s*11,\s*19\s*\)/.test(read(path)),
  );
  expect(cutters).toEqual([]);
  // The one cut is as it was.
  expect(read("src/pages/packetText.ts")).toContain(
    [
      "export function utcDay(time: string): string {",
      "  return time.slice(0, 10);",
      "}",
    ].join("\n"),
  );
});

// protects=V2-25 of docs/specs/v2-vendor-records.md: the reader's own day is read here, in the one file that builds a calendar object: the day of the browser's clock in the browser's zone, written as a day the server sends is written;
// fails_when=`readersDay` gives the UTC day or the day of a zone the reader is not in, writes a month or a day of one digit, or keeps the zone it was first asked in;
// no_claim=the clock is set by the test, around one midnight and in three zones; that a page gets its day through `today()` of `today.ts` is `today.test.ts`'s.
test("the reader's day is the day of the clock in the reader's zone", async () => {
  // Taken here, so that no line this file held before is changed.
  const { readersDay } = await import("./times");
  vi.useFakeTimers({ toFake: ["Date"] });
  try {
    // The last second of Dec 15, 2026 in Los Angeles, and the first of
    // Dec 16.
    vi.setSystemTime(new Date("2026-12-16T07:59:59Z"));
    expect(readersDay()).toBe("2026-12-15");
    vi.setSystemTime(new Date("2026-12-16T08:00:00Z"));
    expect(readersDay()).toBe("2026-12-16");
    // At that last second, for a reader in Kolkata and for one in New
    // York: the zone is read each time the day is asked.
    vi.setSystemTime(new Date("2026-12-16T07:59:59Z"));
    zoneForThisTest("Asia/Kolkata");
    expect(readersDay()).toBe("2026-12-16");
    zoneForThisTest("America/New_York");
    expect(readersDay()).toBe("2026-12-16");
    // A month and a day of one digit are written with two.
    vi.setSystemTime(new Date("2027-03-05T20:00:00Z"));
    expect(readersDay()).toBe("2027-03-05");
    expect(dayInWords(readersDay())).toBe("Mar 5, 2027");
  } finally {
    vi.useRealTimers();
  }
});
