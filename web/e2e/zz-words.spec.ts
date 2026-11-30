import { expect, type Locator, type Page, test } from "@playwright/test";
import { labelPattern } from "./zz-names-file";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// One set of words (docs/specs/u3-one-set-of-words.md, U3-23 and U3-24),
// in a real browser and against the world as `make check` leaves it before
// this file: `assoc-001` alone has books, closed through February 2025,
// with one bill to approve and 24 to pay; the inbox holds one email whose
// coding was approved and two that need a person; and five runs of three
// agents are listed. Its name puts it after every file that changes the
// world, and it issues no command: the one request it makes that is not a
// GET is the sign-in.
//
// The browser's zone is Los Angeles, as the photographs' is. One test
// opens the Audit log twice more, in German and in the zone of Kolkata.
const SMALL = { width: 390, height: 844 };
const ZONE = "America/Los_Angeles";

test.use({ viewport: { width: 1440, height: 960 }, timezoneId: ZONE });

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

function heading(page: Page, text: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level });
}

/** The texts of what a locator finds, in order. */
function texts(found: Locator): Promise<string[]> {
  return found.evaluateAll((elements) =>
    elements.map((element) => element.textContent ?? ""),
  );
}

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

/** A day in words read back as it is stored: "Feb 3, 2025" is
 * "2025-02-03". A text that is no day in words is the empty text. */
function storedDay(words: string): string {
  const found = /^([A-Z][a-z]{2}) ([0-9]{1,2}), ([0-9]{4})$/.exec(words);
  const month = MONTHS.indexOf(found?.[1] ?? "") + 1;
  if (found === null || month === 0) {
    return "";
  }
  return `${found[3]}-${String(month).padStart(2, "0")}-${(found[2] ?? "").padStart(2, "0")}`;
}

// How far each zone's name stands from UTC, in minutes: the names a time
// of these tests can end with.
const OFFSETS: Record<string, number> = {
  PST: -8 * 60,
  PDT: -7 * 60,
  "GMT+5:30": 5 * 60 + 30,
  UTC: 0,
};

// A time as the screens write one: "Nov 28, 2026, 1:54:19 PM PST".
const TIME =
  /^([A-Z][a-z]{2}) ([0-9]{1,2}), ([0-9]{4}), (1[0-2]|[1-9]):([0-5][0-9]):([0-5][0-9]) (AM|PM) (\S+)$/;

/**
 * The moment a time in words names, in milliseconds, worked out here from
 * the words alone: the day and the time of day in the zone the text ends
 * with, taken back to UTC by that zone's distance from it.
 */
function momentOf(words: string): number {
  const found = TIME.exec(words);
  expect(found, `"${words}" is no time in words`).not.toBeNull();
  const [
    ,
    month = "",
    day = "",
    year = "",
    hour = "",
    minute = "",
    second = "",
    half = "",
    zone = "",
  ] = found ?? [];
  const offset = OFFSETS[zone];
  expect(offset, `the zone of "${words}"`).toBeDefined();
  const hours = (Number(hour) % 12) + (half === "PM" ? 12 : 0);
  return (
    Date.UTC(
      Number(year),
      MONTHS.indexOf(month),
      Number(day),
      hours,
      Number(minute),
      Number(second),
    ) -
    (offset ?? 0) * 60_000
  );
}

/** The moment a title names: "2026-11-28 21:54:19 UTC". */
function momentOfTitle(title: string): number {
  const found =
    /^([0-9]{4})-([0-9]{2})-([0-9]{2}) ([0-9]{2}):([0-9]{2}):([0-9]{2}) UTC$/.exec(
      title,
    );
  expect(found, `"${title}" is no UTC value`).not.toBeNull();
  const [, year, month, day, hour, minute, second] = (found ?? []).map(Number);
  return Date.UTC(
    year ?? 0,
    (month ?? 1) - 1,
    day ?? 1,
    hour ?? 0,
    minute ?? 0,
    second ?? 0,
  );
}

/** The moment the server sent, to the second: the `datetime` of a time. */
function momentSent(sent: string): number {
  expect(sent).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$/);
  return Date.parse(`${sent.slice(0, 19)}Z`);
}

/** The Audit log with Action set to "Make a board packet", and its first
 * row's time: its words, its title and the value the server sent. */
async function firstPacketTime(page: Page) {
  await side(page)
    .getByRole("link", { name: "Audit log", exact: true })
    .click();
  await expect(heading(page, "Audit log")).toBeVisible();
  await page
    .getByLabel("Action")
    .selectOption({ label: "Make a board packet" });
  const rows = page.locator("table.audit tbody tr");
  await expect(rows.first().locator(".command-name")).toHaveText(
    "make_board_packet",
  );
  const time = rows.first().locator("time");
  return {
    rows,
    words: (await time.textContent()) ?? "",
    title: (await time.getAttribute("title")) ?? "",
    sent: (await time.getAttribute("datetime")) ?? "",
  };
}

// protects=U3-23: in the Audit log of the world a person reads every command as a phrase, with its name as stored under it and nowhere else, can choose any command in words, and reads a time in their own zone that names the moment the server stored;
// fails_when=a first line of a cell of Action holds an underscore, a second line is not a name of lower-case letters and underscores, the filter Action sends its words or shows another command's rows, fewer than three packets' entries show, the first row's time is not in the form of the spec for a reader in Los Angeles, its title is not the UTC value, the two do not name the moment of its `datetime`, or anything but the sign-in is sent;
// no_claim=Chromium only; the first page of the log, fifty entries, and the entries of one command; the world of seed 1 at full scale as the gate's earlier files leave it.
test("the Audit log reads every command in words and a time in the reader's zone", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const main = page.getByRole("main");

  await side(page)
    .getByRole("link", { name: "Audit log", exact: true })
    .click();
  await expect(heading(page, "Audit log")).toBeVisible();
  await expect(main.locator("table.audit thead th")).toHaveText([
    "Time",
    "Actor",
    "Action",
    "What",
    "Outcome",
    "Association",
  ]);
  const rows = main.locator("table.audit tbody tr");
  await expect(rows).toHaveCount(50);

  // Each cell of Action: two lines, a phrase and the name as stored.
  const phrases = await texts(rows.locator("td:nth-child(3) .command-phrase"));
  const names = await texts(rows.locator("td:nth-child(3) .command-name"));
  expect(phrases).toHaveLength(50);
  expect(names).toHaveLength(50);
  for (const phrase of phrases) {
    expect(phrase).toMatch(/^[A-Z][A-Za-z' -]+$/);
    expect(phrase).not.toContain("_");
  }
  for (const name of names) {
    expect(name).toMatch(/^[a-z]+(_[a-z]+)*$/);
  }
  // A cell holds those two and nothing else, and no name stands elsewhere.
  const cells = await texts(rows.locator("td:nth-child(3)"));
  expect(cells).toEqual(
    phrases.map((phrase, place) => `${phrase} ${names[place]}`),
  );
  await expect(main.locator(".command-name")).toHaveCount(50);
  // How each call ended is in words: nothing of a row is a stored value.
  for (const outcome of await texts(rows.locator("td:nth-child(5)"))) {
    expect(outcome).toMatch(/^[A-Z][a-z]/);
    expect(outcome).not.toContain("_");
  }

  // The filter Action holds "All" and the commands the log holds, in
  // words, and sends the name: one choice for each name of the reading
  // the page asks for them, which is asked here once more with the
  // page's own session. No number of commands is written out.
  const action = page.getByLabel("Action");
  const held: string[] = (
    await (await page.request.get("/api/audit/commands")).json()
  ).items;
  expect(held.length).toBeGreaterThan(0);
  await expect(action.locator("option")).toHaveCount(held.length + 1);
  const offered = await action
    .locator("option")
    .evaluateAll((found) =>
      found.map((option) => (option as HTMLOptionElement).value),
    );
  expect(offered.slice(1).sort()).toEqual([...held].sort());
  expect((await texts(action.locator("option")))[0]).toBe("All");
  for (const choice of await texts(action.locator("option"))) {
    expect(choice).not.toContain("_");
  }
  const asked = page.waitForRequest(
    (request) => new URL(request.url()).pathname === "/api/audit",
  );
  await action.selectOption({ label: "Make a board packet" });
  expect(new URL((await asked).url()).searchParams.get("command_name")).toBe(
    "make_board_packet",
  );
  await expect(rows.first().locator(".command-name")).toHaveText(
    "make_board_packet",
  );
  const packets = await texts(rows.locator(".command-name"));
  expect(packets.length).toBeGreaterThanOrEqual(3);
  expect(new Set(packets)).toEqual(new Set(["make_board_packet"]));
  // A packet that was made reads as done, and one an agent proposed as a
  // thing proposed.
  for (const phrase of await texts(rows.locator(".command-phrase"))) {
    expect(["Made a board packet", "Make a board packet"]).toContain(phrase);
  }
  expect(await texts(rows.locator(".command-phrase"))).toContain(
    "Made a board packet",
  );

  // The first row's time: the reader's own, with the UTC value as its
  // title, and both name the moment the server sent.
  const time = rows.first().locator("time");
  const words = (await time.textContent()) ?? "";
  const title = (await time.getAttribute("title")) ?? "";
  const sent = (await time.getAttribute("datetime")) ?? "";
  expect(words).toMatch(TIME);
  expect(words).toMatch(/ (PST|PDT)$/);
  expect(words).toMatch(/^[\u0020-\u007e]+$/);
  expect(title).toMatch(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC$/);
  expect(momentOf(words)).toBe(momentSent(sent));
  expect(momentOfTitle(title)).toBe(momentSent(sent));
  // Newest first, by the moments the server sent.
  const moments = await rows
    .locator("time")
    .evaluateAll((found) =>
      found.map((one) => one.getAttribute("datetime") ?? ""),
    );
  expect(moments).toEqual([...moments].sort().reverse());

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U3-23: a time reads the same to every reader of a zone, whatever language their browser has, and is the reader's own in another zone, with one UTC value behind both;
// fails_when=a browser set to German writes the zone's name or the month another way than one set to English, a reader in Kolkata is shown the time of Los Angeles, the title differs between two zones, or either page sends anything but the sign-in;
// no_claim=Chromium only; two languages and two zones; one row of the log, the newest entry of a packet.
test("a time is the same text in German, and the reader's own in Kolkata", async ({
  page,
  browser,
  baseURL,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const here = await firstPacketTime(page);
  expect(here.words).toMatch(/ (PST|PDT)$/);

  // A second context: the same zone, and German for its language.
  const german = await browser.newContext({
    baseURL,
    locale: "de-DE",
    timezoneId: ZONE,
    viewport: { width: 1440, height: 960 },
  });
  const germanPage = await german.newPage();
  const germanMade = watchRequests(germanPage);
  await signInAsAdmin(germanPage);
  expect(await germanPage.evaluate(() => navigator.language)).toBe("de-DE");
  const inGerman = await firstPacketTime(germanPage);
  expect(inGerman.sent).toBe(here.sent);
  expect(inGerman.words).toBe(here.words);
  expect(inGerman.title).toBe(here.title);
  expect(germanMade).toEqual(["POST /api/auth/login"]);
  await german.close();

  // A third: the zone of Kolkata.
  const kolkata = await browser.newContext({
    baseURL,
    timezoneId: "Asia/Kolkata",
    viewport: { width: 1440, height: 960 },
  });
  const kolkataPage = await kolkata.newPage();
  const kolkataMade = watchRequests(kolkataPage);
  await signInAsAdmin(kolkataPage);
  const there = await firstPacketTime(kolkataPage);
  expect(there.sent).toBe(here.sent);
  expect(there.title).toBe(here.title);
  expect(there.words).toMatch(TIME);
  expect(there.words).toMatch(/ GMT\+5:30$/);
  expect(there.words).not.toBe(here.words);
  // Another text, and the same moment.
  expect(momentOf(there.words)).toBe(momentOf(here.words));
  expect(momentOf(there.words)).toBe(momentSent(here.sent));
  expect(kolkataMade).toEqual(["POST /api/auth/login"]);
  await kolkata.close();

  expect(made).toEqual(["POST /api/auth/login"]);
});

/** A value of the first block of the style sheet, as a browser computes
 * a colour: "#eef1f6" is "rgb(238, 241, 246)". */
async function colourOf(page: Page, name: string): Promise<string> {
  const hex = (
    await page.evaluate(
      (property) =>
        getComputedStyle(document.documentElement).getPropertyValue(property),
      name,
    )
  ).trim();
  expect(hex, name).toMatch(/^#[0-9a-f]{6}$/);
  const part = (at: number) => Number.parseInt(hex.slice(at, at + 2), 16);
  return `rgb(${part(1)}, ${part(3)}, ${part(5)})`;
}

// protects=U3-24: after `make check` the founder finds the one set of words in the world: counts with their nouns on Today, days in words on Work, the states of the inbox, the five runs under Status with the report's month in words, a trail in phrases, a rejected step on the quiet ground, a bill to pay in amber, the dollars of the vendors under Unpaid, and the tab Board packets;
// fails_when=a pill of Today does not name the associations it counts or counts none, the square of `assoc-001` does not read its items and its month in words, its bills are not one line to approve and one to pay, each with its count and its noun, the day of an invoice email on Work is not in words, the inbox does not open on the two that need a person or does not hold one Approved among three under "All", the runs are not Not used, Finalized, and then one Approved and two that need a person, newest first, the approved run's trail lacks one of its three phrases, the step "Propose the answers" of the questionnaire's run does not read Rejected on the quiet ground, a bill to pay is not an amber pill "To pay", the vendors have a column "Waiting", the tabs hold "Packets", or anything but the sign-in is sent;
// no_claim=Chromium only; the admin; the world of seed 1 at full scale as the gate's earlier files leave it, in which no proposal waits: "To decide" is met in the photographs, from answers written in their file.
test("the states, the counts and the days of the world read in the one set of words", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const under = await associationPath(page);
  const main = page.getByRole("main");

  // Today: each pill names what it counts, and Taylor's square its items
  // and its month.
  await page.goto("/today?scope=all");
  await expect(heading(page, "Today")).toBeVisible();
  // The two pills that are drawn. No association has books and nothing
  // waiting, so there is no green pill: no pill holds a zero.
  const counts = main.locator(".board-counts .pill");
  await expect(counts).toHaveText([
    "1 association with work waiting",
    "49 associations with no books yet",
  ]);
  for (const count of await texts(counts)) {
    expect(count).toMatch(/^[1-9]\d* associations? with /);
  }
  await expect(counts.nth(0)).toHaveClass("pill amber");
  await expect(counts.nth(1)).toHaveClass("pill grey");
  await expect(main.locator(".board-counts .pill.green")).toHaveCount(0);
  const square = main.locator(".board a.square").filter({ hasText: name });
  await expect(square.locator(".square-state")).toHaveText("25 items waiting");
  await expect(square.locator(".square-closed")).toHaveText(
    "Closed through February 2025",
  );

  // Work, Taylor: its bills are one line to approve and one to pay, each
  // its count with its noun, what its bills come to, the day the first of
  // them is due, in words, with the mark after it, and the association's
  // name. No clock is set here: each mark is of a day on or before Apr 9,
  // 2025, which is past on every day this file can run.
  await square.click();
  await expect(heading(page, "Work")).toBeVisible();
  await expect(heading(page, name, 2)).toBeVisible();
  const cards = main.locator(".table-card");
  await expect(cards.locator("caption")).toHaveText([
    "Bills to approve 1",
    "Bills to pay 24",
  ]);
  // A line's second cell holds what its bills come to, as an amount.
  await expect(cards.nth(0).locator("tbody tr > *")).toHaveText([
    "1 bill to approve",
    /^\d{1,3}(,\d{3})*\.\d\d$/,
    "First due Apr 9, 2025Overdue",
    name,
  ]);
  await expect(cards.nth(1).locator("tbody tr > *")).toHaveText([
    "24 bills to pay",
    /^\d{1,3}(,\d{3})*\.\d\d$/,
    "First due Mar 4, 2025Overdue",
    name,
  ]);
  // No day of the page is left as stored.
  expect(await main.textContent()).not.toMatch(/\d{4}-\d\d-\d\d/);

  // All work: each email that needs a person, with its reason framed.
  await main.getByRole("link", { name: "All work", exact: true }).click();
  await expect(cards.locator("caption").first()).toHaveText(
    "Invoice emails for a person 2",
  );
  for (const detail of await texts(
    cards.nth(0).locator("tbody tr td:nth-child(2)"),
  )) {
    expect(detail).toMatch(/^Needs a person: \S/);
  }
  await expect(cards.nth(0).locator(".work-reason")).toHaveCount(2);
  // A day of Work is in words: the two emails were received on one day,
  // which reads back to the day as stored.
  const days = await texts(cards.nth(0).locator("tbody tr td:nth-child(3)"));
  expect(days).toEqual(["Mar 10, 2025", "Mar 10, 2025"]);
  expect(days.map(storedDay)).toEqual(["2025-03-10", "2025-03-10"]);

  // The inbox as it opens: the two that need a person, received on a day
  // in words.
  await page.goto("/invoices");
  await expect(heading(page, "Invoice inbox")).toBeVisible();
  const emails = main.locator("table.emails tbody tr");
  await expect(emails).toHaveCount(2);
  await expect(emails.locator("td:nth-child(7)")).toHaveText([
    "Needs a person",
    "Needs a person",
  ]);
  await expect(emails.locator("td:nth-child(1)")).toHaveText([
    "Mar 10, 2025",
    "Mar 10, 2025",
  ]);
  await expect(emails.locator(".pill.amber")).toHaveCount(2);
  await expect(emails.locator(".pill.green")).toHaveCount(0);
  // With Status on "All": three, one Approved in green among them.
  await main.getByLabel("Status").selectOption({ label: "All" });
  await expect(emails).toHaveCount(3);
  expect((await texts(emails.locator("td:nth-child(7)"))).sort()).toEqual([
    "Approved",
    "Needs a person",
    "Needs a person",
  ]);
  await expect(emails.locator("td:nth-child(1)")).toHaveText([
    "Mar 10, 2025",
    "Mar 10, 2025",
    "Mar 10, 2025",
  ]);
  await expect(emails.locator(".pill.amber")).toHaveCount(2);
  await expect(emails.locator(".pill.green")).toHaveCount(1);

  // The agents: five runs under Status, newest first.
  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(main.locator("table.runs thead th")).toHaveText([
    "Agent",
    "Subject",
    "Status",
    "Detail",
    "When",
  ]);
  const runs = main.locator("table.runs tbody tr");
  await expect(runs).toHaveCount(5);
  const statuses = await texts(runs.locator("td:nth-child(3)"));
  expect(statuses.slice(0, 2)).toEqual(["Not used", "Finalized"]);
  expect(statuses.slice(2).sort()).toEqual([
    "Approved",
    "Needs a person",
    "Needs a person",
  ]);
  await expect(runs.nth(0).locator("td:nth-child(2)")).toHaveText(
    `${name} · January 2025`,
  );
  const started = await runs
    .locator("time")
    .evaluateAll((found) =>
      found.map((one) => one.getAttribute("datetime") ?? ""),
    );
  expect(started).toHaveLength(5);
  expect(started).toEqual([...started].sort().reverse());
  // To the minute, in the reader's zone.
  for (const when of await texts(runs.locator("time"))) {
    expect(when).toMatch(
      /^[A-Z][a-z]{2} \d{1,2}, \d{4}, (1[0-2]|[1-9]):[0-5]\d (AM|PM) (PST|PDT)$/,
    );
  }

  // The approved run: its trail in phrases.
  await runs
    .filter({ has: page.getByRole("cell", { name: "Approved", exact: true }) })
    .getByRole("link")
    .click();
  await expect(heading(page, "Invoice agent", 2)).toBeVisible();
  const trail = main.locator("table.audit tbody tr");
  await expect(main.locator("table.audit thead th")).toHaveText([
    "When",
    "Who",
    "Action",
    "Outcome",
  ]);
  expect(await texts(trail.locator("td:nth-child(3)"))).toEqual([
    "Record a bill",
    "Recorded the coding of an invoice email",
    "Recorded a bill",
    "Approved a proposal",
  ]);
  expect(await texts(trail.locator("td:nth-child(4)"))).toEqual([
    "Proposed",
    "Done",
    "Done",
    "Done",
  ]);
  await expect(main.locator(".command-name")).toHaveCount(0);
  expect(await main.textContent()).not.toContain("_");

  // The questionnaire's run: the step whose proposal the manager rejected
  // reads Rejected, on the quiet ground, under a cross.
  await page.goBack();
  await expect(runs).toHaveCount(5);
  await runs.nth(1).getByRole("link").click();
  await expect(heading(page, "Lender questionnaire agent", 2)).toBeVisible();
  await expect(main.locator(".run-trigger p").first()).toHaveText(
    "A lender's questionnaire was added",
  );
  const rejected = main
    .locator("table.run-steps tbody tr")
    .filter({ hasText: "Propose the answers" });
  await expect(rejected).toHaveClass("step rejected");
  await expect(rejected.locator(".visually-hidden")).toHaveText("Rejected");
  await expect(rejected.locator("svg")).toHaveClass("step-sign rejected");
  await expect(rejected.locator("svg")).toHaveAttribute("aria-hidden", "true");
  await expect(rejected.locator("td")).toHaveText(
    new RegExp(
      `^Rejected by ${labelPattern("manager1@example.com")} on [A-Z][a-z]{2} \\d{1,2}, \\d{4}$`,
    ),
  );
  const ground = await rejected
    .locator("td")
    .evaluate((cell) => [
      getComputedStyle(cell).backgroundColor,
      getComputedStyle(cell).color,
    ]);
  expect(ground).toEqual([
    await colourOf(page, "--line-soft"),
    await colourOf(page, "--muted"),
  ]);
  // A step that is done stands on another ground.
  const done = main
    .locator("table.run-steps tbody tr")
    .filter({ hasText: "Finalize the answers" });
  await expect(done).toHaveClass("step done");
  expect(
    await done
      .locator("td")
      .evaluate((cell) => getComputedStyle(cell).backgroundColor),
  ).toBe(await colourOf(page, "--green-tint"));

  // Bills: a bill to pay is an amber pill that reads "To pay".
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  await expect(main.locator(".bill-figures dt")).toHaveText([
    "Unpaid",
    "To approve",
    "To pay",
    "Overdue",
  ]);
  const toPay = main
    .locator("table.bills tbody tr .pill")
    .filter({ hasText: /^To pay$/ });
  await expect(toPay).toHaveCount(24);
  await expect(toPay.first()).toHaveClass("pill amber");
  expect(
    await toPay
      .first()
      .evaluate((pill) => [
        getComputedStyle(pill).backgroundColor,
        getComputedStyle(pill).color,
      ]),
  ).toEqual([
    await colourOf(page, "--amber-tint"),
    await colourOf(page, "--amber-ink"),
  ]);
  await expect(
    main
      .locator("table.bills tbody tr .pill")
      .filter({ hasText: /^To approve$/ }),
  ).toHaveCount(1);

  // The tabs of Taylor hold "Board packets", and none reads "Packets".
  const tabs = await texts(
    page
      .getByRole("navigation", { name: "Association", exact: true })
      .locator("a"),
  );
  expect(tabs).toContain("Board packets");
  expect(tabs).not.toContain("Packets");

  // Vendors: the dollars of the bills that wait stand under Unpaid.
  await page.goto("/vendors");
  await expect(heading(page, "Vendors")).toBeVisible();
  // The heading is drawn before the list is answered, and `texts` does not
  // wait: the table's seven columns are waited for first.
  await expect(main.locator("table thead th")).toHaveCount(7);
  const columns = await texts(main.locator("table thead th"));
  expect(columns).toContain("Unpaid");
  expect(columns).not.toContain("Waiting");
  expect(columns).toContain("Standing");

  expect(made).toEqual(["POST /api/auth/login"]);
});

/** How wide the document is, and how wide the window. */
function widths(page: Page): Promise<{ document: number; window: number }> {
  return page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
}

// protects=U3-24 and part 8 of the spec: on a telephone the Audit log, the Agents page and Today are no wider than the window, the Audit log's table scrolls inside its card, and a command's name under its phrase stands on one line;
// fails_when=at 390 by 844 the document of one of the three is wider than the window, the Audit log's table is not wider than its card or the card does not scroll sideways, or a command's name is broken over two lines;
// no_claim=Chromium only; one size of window; the first fifty entries of the world's log.
test("on a telephone the Audit log, the Agents page and Today fit the window", async ({
  page,
}) => {
  const made = watchRequests(page);
  await signInAsAdmin(page);
  await page.setViewportSize(SMALL);
  const main = page.getByRole("main");
  async function fits(where: string) {
    const { document, window } = await widths(page);
    expect(window, where).toBe(SMALL.width);
    expect(document, where).toBeLessThanOrEqual(window);
  }

  await page.goto("/audit");
  await expect(heading(page, "Audit log")).toBeVisible();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(50);
  await fits("the Audit log");
  // The table is wider than its card, and the card scrolls sideways.
  const card = main.locator(".table-card");
  const sizes = await card.evaluate((element) => ({
    card: element.clientWidth,
    table: element.querySelector("table")?.scrollWidth ?? 0,
    scrolls: getComputedStyle(element).overflowX,
    inside: element.scrollWidth,
  }));
  expect(sizes.table).toBeGreaterThan(sizes.card);
  expect(sizes.inside).toBeGreaterThan(sizes.card);
  expect(["auto", "scroll"]).toContain(sizes.scrolls);
  expect(sizes.card).toBeLessThanOrEqual(SMALL.width);
  // Each command's name stands on one line: one box for its text.
  const lines = await main.locator(".command-name").evaluateAll((names) =>
    names.map((name) => {
      const range = document.createRange();
      range.selectNodeContents(name);
      return {
        boxes: range.getClientRects().length,
        wraps: getComputedStyle(name).whiteSpace,
        // On a line of its own, under the phrase.
        under:
          name.getBoundingClientRect().top >=
          (name.previousElementSibling?.getBoundingClientRect().bottom ?? 0) -
            1,
      };
    }),
  );
  expect(lines).toHaveLength(50);
  for (const line of lines) {
    expect(line).toEqual({ boxes: 1, wraps: "nowrap", under: true });
  }

  await page.goto("/agents");
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(main.locator("table.runs tbody tr")).toHaveCount(5);
  await fits("the Agents page");

  await page.goto("/today?scope=all");
  await expect(heading(page, "Today")).toBeVisible();
  // One square is a link, and two pills are drawn: the squares with no
  // books stand behind their button.
  await expect(main.locator(".board a.square")).toHaveCount(1);
  await expect(main.locator(".board-counts .pill")).toHaveCount(2);
  await fits("Today");

  expect(made).toEqual(["POST /api/auth/login"]);
});
