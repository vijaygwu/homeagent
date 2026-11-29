import { expect, type Locator, type Page, test } from "@playwright/test";
import { associationName, signInAsAdmin, watchRequests } from "./zz-staff";

// The work in view (docs/specs/m2-2-work-in-view.md, W-11 to W-13), in a
// real browser and against the world as `make check` leaves it before this
// file: `assoc-001` alone has books, closed through February 2025, with
// three packets for that month, one open bill, the one recorded from the
// inbox, and 24 approved bills that are not paid; the inbox holds three
// emails, one whose proposal `manager1@example.com` approved and two that
// need a person. Its name puts it after every file that changes the world,
// and it issues no command: the one request it makes that is not a GET is
// the sign-in.
const SMALL = { width: 390, height: 844 };

function side(page: Page): Locator {
  return page.getByRole("navigation", { name: "Main", exact: true });
}

/** The words of the links of the side navigation that are marked as the
 * place a person is in. */
async function marked(page: Page): Promise<string[]> {
  return side(page)
    .locator('a[aria-current="page"]')
    .evaluateAll((links) => links.map((link) => link.textContent ?? ""));
}

function heading(page: Page, text: string, level = 1): Locator {
  return page
    .getByRole("main")
    .getByRole("heading", { name: text, exact: true, level });
}

/** The rows of a table's body, each as the text of its cells. */
async function rows(table: Locator): Promise<string[][]> {
  return table
    .locator("tbody tr")
    .evaluateAll((found) =>
      found.map((row) =>
        Array.from(row.children).map((cell) => cell.textContent ?? ""),
      ),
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

/** The moments of a table's times, as the server sent them: the
 * `datetime` of each `time` element of its body, in the table's order.
 * They are written in UTC, so their order as text is their order in time. */
async function moments(table: Locator): Promise<string[]> {
  const sent = await table
    .locator("tbody time")
    .evaluateAll((found) =>
      found.map((time) => time.getAttribute("datetime") ?? ""),
    );
  for (const moment of sent) {
    expect(moment).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$/);
  }
  return sent;
}

// protects=W-13: after `make check` the founder finds the board of fifty squares with the one association that has work, that association's bills by kind, and the five runs of the three agents, with the steps and the trail of the invoice agent's approved one, each a click from the last;
// fails_when=the board does not hold 50 squares, 49 of them with no books, the square of `assoc-001` does not say "25 items waiting" and "Closed through February 2025", the line of 2 unplaced items is missing, the work of that association is not 1 bill to approve and 24 to pay with twenty shown and "and 4 more", the agents' list is not the five runs with their agents' names in order, the invoice agent's three are not one Approved and two that need a person, the approved run does not say who approved it, its trail is not the four entries in order, the wrong link of the side navigation is marked on a page, a link of an item leads nowhere, or anything but the sign-in is sent;
// no_claim=Chromium only; the admin, who is assigned no association; the world of seed 1 at full scale as the gate's earlier files leave it.
test("the board, the work of an association and an agent's run show what the world holds", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const main = page.getByRole("main");

  // Today, by the side navigation. The admin is assigned no association,
  // so with no scope asked for the answer is All.
  await side(page).getByRole("link", { name: "Today", exact: true }).click();
  await expect(page).toHaveURL(/\/today$/);
  await expect(heading(page, "Today")).toBeVisible();
  const all = main.getByRole("link", { name: "All", exact: true });
  await expect(all).toHaveAttribute("aria-current", "page");
  await expect(all).toHaveAttribute("href", "/today?scope=all");
  await all.click();
  await expect(page).toHaveURL(/\/today\?scope=all$/);
  await expect(all).toHaveAttribute("aria-current", "page");
  await expect(
    main.getByRole("link", { name: "Mine", exact: true }),
  ).not.toHaveAttribute("aria-current");
  expect(await marked(page)).toEqual(["Today"]);

  // Fifty squares, 49 of them with no books, and the one that waits.
  const squares = main.locator(".board a.square");
  await expect(squares).toHaveCount(50);
  await expect(squares.filter({ hasText: "No books yet" })).toHaveCount(49);
  await expect(main.locator(".board a.square.no_books")).toHaveCount(49);
  const square = squares.filter({ hasText: name });
  await expect(square).toHaveCount(1);
  await expect(square).toHaveClass("square waiting");
  await expect(square.locator(".square-state")).toHaveText("25 items waiting");
  await expect(square.locator(".square-closed")).toHaveText(
    "Closed through February 2025",
  );
  await expect(main.locator(".board-counts span")).toHaveText([
    "1 association with work waiting",
    "0 associations with nothing waiting",
    "49 associations with no books yet",
  ]);
  // Above them, the two emails that need a person: they belong to no
  // association.
  const unplaced = main.getByRole("link", {
    name: "2 items belong to no association",
    exact: true,
  });
  await expect(unplaced).toHaveAttribute("href", "/work");
  // The admin has no association of their own: no square has the rule.
  await expect(main.locator(".board a.square.mine")).toHaveCount(0);
  // Under Mine the admin has no square, and the two items still.
  await main.getByRole("link", { name: "Mine", exact: true }).click();
  await expect(page).toHaveURL(/\/today\?scope=mine$/);
  await expect(
    main.getByRole("link", { name: "Mine", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(squares).toHaveCount(0);
  await expect(unplaced).toBeVisible();
  await all.click();
  await expect(squares).toHaveCount(50);

  // The work of `assoc-001`, by its square.
  await square.click();
  await expect(page).toHaveURL(/\/work\?association_id=[0-9a-f-]{36}$/);
  const associationId = new URL(page.url()).searchParams.get("association_id");
  await expect(heading(page, "Work")).toBeVisible();
  await expect(heading(page, name, 2)).toBeVisible();
  expect(await marked(page)).toEqual(["Work"]);
  await expect(main.getByRole("link", { name: "Mine" })).toHaveCount(0);
  const cards = main.locator(".table-card");
  await expect(cards.locator("caption")).toHaveText([
    "Bills to approve 1",
    "Bills to pay 24",
  ]);
  // The one bill to approve is the one recorded from the inbox.
  const toApprove = await rows(cards.nth(0));
  expect(toApprove).toHaveLength(1);
  expect(toApprove[0]?.slice(1)).toEqual([
    "DEMO-0001 · 1,250.00",
    "Mar 10, 2025",
    name,
  ]);
  // The first twenty of the bills to pay, oldest first, and how many more.
  const toPay = await rows(cards.nth(1));
  expect(toPay).toHaveLength(21);
  expect(toPay[20]).toEqual(["and 4 more"]);
  // The days are in words: read back, they stand oldest first.
  const dates = toPay.slice(0, 20).map((row) => storedDay(row[2] ?? ""));
  expect(dates).toEqual([...dates].sort());
  for (const row of toPay.slice(0, 20)) {
    expect(storedDay(row[2] ?? ""), row[2]).toMatch(/^2025-0[12]-\d\d$/);
    expect(row[3]).toBe(name);
  }
  // A bill's link leads to the bills of that association, with the status
  // in the address, which that page reads.
  const under = `/associations/${associationId}`;
  await expect(cards.nth(1).getByRole("link").first()).toHaveAttribute(
    "href",
    `${under}/bills?status=approved`,
  );
  await cards.nth(0).getByRole("link").click();
  await expect(page).toHaveURL(new RegExp(`${under}/bills\\?status=open$`));
  await expect(heading(page, "Bills")).toBeVisible();
  await expect(main.locator("tbody tr")).toHaveCount(1);
  await expect(
    main.getByRole("cell", { name: "DEMO-0001", exact: true }),
  ).toBeVisible();
  await page.goBack();
  await expect(heading(page, name, 2)).toBeVisible();

  // All work: with no association, everybody's, which for the admin is
  // all of it: the two emails beside the bills.
  await main.getByRole("link", { name: "All work", exact: true }).click();
  await expect(page).toHaveURL(/\/work$/);
  await expect(
    main.getByRole("link", { name: "All", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(cards.locator("caption")).toHaveText([
    "Invoice emails for a person 2",
    "Bills to approve 1",
    "Bills to pay 24",
  ]);
  const emails = await rows(cards.nth(0));
  expect(emails.map((row) => row[3])).toEqual([
    "Invoice inbox",
    "Invoice inbox",
  ]);
  expect(emails.map((row) => row[2])).toEqual(["Mar 10, 2025", "Mar 10, 2025"]);
  await expect(cards.nth(0).getByRole("link").first()).toHaveAttribute(
    "href",
    "/invoices",
  );

  // The agents: five runs, newest first: the board report agent's, the
  // lender questionnaire agent's, and the invoice agent's three, one
  // Approved and two that need a person.
  await side(page).getByRole("link", { name: "Agents", exact: true }).click();
  await expect(page).toHaveURL(/\/agents$/);
  await expect(heading(page, "Agents")).toBeVisible();
  expect(await marked(page)).toEqual(["Agents"]);
  const runs = main.locator("table.runs tbody tr");
  await expect(runs).toHaveCount(5);
  await expect(runs.locator("td:nth-child(1)")).toHaveText([
    "Board report agent",
    "Lender questionnaire agent",
    "Invoice agent",
    "Invoice agent",
    "Invoice agent",
  ]);
  const outcomes = runs.locator("td:nth-child(3)");
  await expect(outcomes.filter({ hasText: /^Approved$/ })).toHaveCount(1);
  await expect(outcomes.filter({ hasText: /^Needs a person$/ })).toHaveCount(2);
  await expect(main.getByRole("button", { name: "Load more" })).toHaveCount(0);

  // The approved run: who approved the bill, and the trail of four.
  await runs
    .filter({ has: page.getByRole("cell", { name: "Approved", exact: true }) })
    .getByRole("link")
    .click();
  await expect(page).toHaveURL(/\/agents\/invoice-coding:[0-9a-f-]{36}$/);
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(heading(page, "Invoice agent", 2)).toBeVisible();
  expect(await marked(page)).toEqual(["Agents"]);
  await expect(main.locator(".run-trigger p").first()).toHaveText(
    "An invoice came by email",
  );
  await expect(main.locator(".run-trigger + p")).toHaveText("Approved");
  await expect(main.locator(".run-trigger + p")).toHaveClass("pill green");
  const steps = main.locator("table.run-steps");
  expect((await rows(steps)).map((row) => row[0])).toEqual([
    "Done Read the email",
    "Done Find the association",
    "Done Find the vendor",
    "Done Choose the account",
    "Done Read the invoice",
    "Done Propose the bill",
  ]);
  const found = await rows(steps);
  expect(found[0]?.[1]).toBe("Invoice DEMO-0001");
  expect(found[1]?.[1]).toBe(name);
  expect(found[4]?.[1]).toBe("DEMO-0001 · Mar 10, 2025 · 1,250.00");
  expect(found[5]?.[1]).toMatch(
    /^Approved by manager1@example\.com on [A-Z][a-z]{2} \d{1,2}, \d{4}$/,
  );
  await expect(
    main.getByText("Worked out from what the agent recorded.", { exact: true }),
  ).toBeVisible();
  await expect(heading(page, "Trail", 3)).toBeVisible();
  // Oldest first: the proposal, the logging, the bill's recording and the
  // approval.
  const trail = await rows(main.locator("table.audit"));
  expect(trail.map((row) => row.slice(1))).toEqual([
    ["Invoice agent", "Record a bill", "Proposed"],
    ["system", "Recorded the coding of an invoice email", "Done"],
    ["manager1@example.com", "Recorded a bill", "Done"],
    ["manager1@example.com", "Approved a proposal", "Done"],
  ]);
  // The order is held by the moments the server sent: a time's text is
  // the reader's own, and does not sort.
  const times = await moments(main.locator("table.audit"));
  expect(times).toHaveLength(trail.length);
  expect(times).toEqual([...times].sort());

  // A run that needs a person: its reason, and a trail of the logging
  // alone.
  await page.goBack();
  await runs
    .filter({
      has: page.getByRole("cell", { name: "Needs a person", exact: true }),
    })
    .first()
    .getByRole("link")
    .click();
  await expect(main.locator(".run-trigger + p")).toHaveText("Needs a person");
  expect((await rows(steps)).map((row) => row[0])).toEqual([
    "Done Read the email",
    "Needs a person Code the invoice",
  ]);
  expect(
    (await rows(main.locator("table.audit"))).map((row) => row.slice(1)),
  ).toEqual([["system", "Recorded the coding of an invoice email", "Done"]]);

  // Nothing was sent but the sign-in: no command, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
});

/** How wide the document is, and how wide the window. */
function widths(page: Page): Promise<{ document: number; window: number }> {
  return page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
}

// protects=W-11 and W-12: on a telephone the board, the work of an association, the agents' list and a run fit the window, and the eight links of the side navigation scroll sideways in the bar's own row while the page does not;
// fails_when=at 390 by 844 the document is wider than the window on one of the four screens, the eight links wrap or push the page sideways, or the last of them cannot be brought into view;
// no_claim=Chromium only; one size of window; a table wider than its card scrolls inside the card, which is its own test's to hold.
test("at 390 by 844 the three pages and a run fit the window, and the eight links scroll in their own row", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const main = page.getByRole("main");

  async function fits(where: string) {
    const { document, window } = await widths(page);
    expect(window, where).toBe(SMALL.width);
    expect(document, where).toBeLessThanOrEqual(window);
  }

  // The board.
  await page.goto("/today?scope=all");
  const square = main.locator(".board a.square").filter({ hasText: name });
  await expect(square).toBeVisible();
  await fits("the board");
  // The eight links stand in one row of the bar, which scrolls sideways.
  const nav = side(page);
  await expect(nav.getByRole("link")).toHaveCount(8);
  const row = await nav.evaluate((element) => ({
    scrolls: element.scrollWidth > element.clientWidth,
    overflow: getComputedStyle(element).overflowX,
    tops: Array.from(element.querySelectorAll("a")).map(
      (link) => link.getBoundingClientRect().top,
    ),
  }));
  expect(row.overflow).toBe("auto");
  expect(row.scrolls).toBe(true);
  expect(new Set(row.tops).size).toBe(1);
  const last = nav.getByRole("link", { name: "Audit log", exact: true });
  await last.scrollIntoViewIfNeeded();
  await expect(last).toBeInViewport({ ratio: 1 });
  await fits("the board, its links scrolled");
  // The bar is as wide as the window, and the page is under it.
  const bar = await page.locator("header.app-header").boundingBox();
  expect(bar?.x).toBe(0);
  expect(bar?.width).toBe(SMALL.width);

  // The work of `assoc-001`: its tables scroll inside their cards.
  await square.click();
  await expect(page).toHaveURL(/\/work\?association_id=[0-9a-f-]{36}$/);
  await expect(main.locator(".table-card").first()).toBeVisible();
  await expect(main.getByText("and 4 more", { exact: true })).toBeVisible();
  await fits("the work of an association");

  // The agents' list, and the approved run.
  await page.goto("/agents");
  const runs = main.locator("table.runs tbody tr");
  await expect(runs).toHaveCount(5);
  await fits("the agents' list");
  await runs
    .filter({ has: page.getByRole("cell", { name: "Approved", exact: true }) })
    .getByRole("link")
    .click();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(4);
  await fits("a run");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=C1-20: after `make check` the founder finds the work of all three agents on the Agents page, and in the runs of the two newer agents what set each off, what the record shows of it and the commands that were part of it;
// fails_when=the list does not hold the five runs with the agents' names in order, the board report agent's is not "Not used" for January 2025 or the lender questionnaire agent's not "Finalized", the questionnaire's run does not show its box, its five steps with the answers counted by label, who rejected the draft and who finalized, or its trail of the proposal, the logging and the rejection, the report's run does not show its box, its three steps with the statements from Cash to Bills waiting, or its trail of three, one of the three pages is wider than a window of 390 by 844, or anything but the sign-in is sent;
// no_claim=Chromium only; the world of seed 1 at full scale as the gate's earlier files leave it: `manager1@example.com` finalized the questionnaire with a change and made January's packet with a changed report, so neither draft waits and neither run shows a proposal that waits; the admin signs in.
test("the runs of the lender questionnaire agent and of the board report agent show what the world holds", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const name = associationName();
  const main = page.getByRole("main");
  const day = "[A-Z][a-z]{2} \\d{1,2}, \\d{4}";

  await side(page).getByRole("link", { name: "Agents", exact: true }).click();
  await expect(heading(page, "Agents")).toBeVisible();
  const runs = main.locator("table.runs tbody tr");
  await expect(runs).toHaveCount(5);
  // Newest first: the two newer agents' runs, then the three it read
  // before, one Approved and two that need a person.
  const listed = await rows(main.locator("table.runs"));
  expect(listed.map((row) => row.slice(0, 3))).toEqual([
    ["Board report agent", `${name} · January 2025`, "Not used"],
    [
      "Lender questionnaire agent",
      `Larkmoor Home Loans · ${name}`,
      "Finalized",
    ],
    ...listed.slice(2).map((row) => row.slice(0, 3)),
  ]);
  expect(listed.slice(2).map((row) => row[0])).toEqual([
    "Invoice agent",
    "Invoice agent",
    "Invoice agent",
  ]);
  expect(
    listed
      .slice(2)
      .map((row) => row[2])
      .sort(),
  ).toEqual(["Approved", "Needs a person", "Needs a person"]);
  // Newest first, by the moments the server sent.
  const times = await moments(main.locator("table.runs"));
  expect(times).toHaveLength(listed.length);
  expect(times).toEqual([...times].sort().reverse());
  // Each outcome is its agent's own pill.
  await expect(runs.nth(0).locator("td:nth-child(3) span")).toHaveClass(
    "pill grey",
  );
  await expect(runs.nth(1).locator("td:nth-child(3) span")).toHaveClass(
    "pill green",
  );

  const box = main.locator(".run-trigger p");
  const outcome = main.locator(".run-trigger + p");
  const steps = main.locator("table.run-steps");
  const trail = main.locator("table.audit");

  // The questionnaire's run: the draft the manager finalized with a change,
  // so its proposal was rejected and the questionnaire is finalized.
  await runs.nth(1).getByRole("link").click();
  await expect(page).toHaveURL(/\/agents\/questionnaire-draft:[0-9a-f-]{36}$/);
  await expect(heading(page, "Agents")).toBeVisible();
  await expect(heading(page, "Lender questionnaire agent", 2)).toBeVisible();
  expect(await marked(page)).toEqual(["Agents"]);
  await expect(box).toHaveText([
    "A lender's questionnaire was added",
    "From Larkmoor Home Loans · Mar 10, 2025",
    new RegExp(`^${name} · \\S.*$`),
  ]);
  await expect(outcome).toHaveText("Finalized");
  await expect(outcome).toHaveClass("pill green");
  const answered = await rows(steps);
  expect(answered.map((row) => row[0])).toEqual([
    "Done Read the questions",
    "Done Read the month's figures",
    "Done Draft the answers",
    "Rejected Propose the answers",
    "Done Finalize the answers",
  ]);
  expect(answered.slice(0, 3).map((row) => row[1])).toEqual([
    "5 questions",
    "February 2025",
    "3 Supported · 1 Needs confirmation · 1 Not found",
  ]);
  expect(answered[3]?.[1]).toMatch(
    new RegExp(`^Rejected by manager1@example\\.com on ${day}$`),
  );
  expect(answered[4]?.[1]).toMatch(
    new RegExp(`^Finalized by manager1@example\\.com on ${day}$`),
  );
  await expect(
    main.getByText("Worked out from what the agent recorded.", { exact: true }),
  ).toBeVisible();
  // Oldest first: the proposal, the logging and the rejection.
  const answersTrail = await rows(trail);
  expect(answersTrail.map((row) => row.slice(1))).toEqual([
    [
      "Lender questionnaire agent",
      "Finalize a lender questionnaire",
      "Proposed",
    ],
    ["system", "Recorded a drafted questionnaire", "Done"],
    ["manager1@example.com", "Rejected a proposal", "Done"],
  ]);
  const answersTimes = await moments(trail);
  expect(answersTimes).toHaveLength(answersTrail.length);
  expect(answersTimes).toEqual([...answersTimes].sort());

  // The report's run: January's draft, whose packet the manager made with
  // a changed report, so its proposal was rejected.
  await page.goBack();
  await expect(runs).toHaveCount(5);
  await runs.nth(0).getByRole("link").click();
  await expect(page).toHaveURL(/\/agents\/board-report-draft:[0-9a-f-]{36}$/);
  await expect(heading(page, "Board report agent", 2)).toBeVisible();
  expect(await marked(page)).toEqual(["Agents"]);
  await expect(box).toHaveText([
    "A month was closed",
    `${name} · January 2025`,
  ]);
  await expect(outcome).toHaveText("Not used");
  await expect(outcome).toHaveClass("pill grey");
  const written = await rows(steps);
  expect(written.map((row) => row[0])).toEqual([
    "Done Read the month's figures",
    "Done Write the report",
    "Rejected Propose the packet",
  ]);
  expect(written[0]?.[1]).toBe("January 2025");
  // The statements of the report, in its order, in the drafted reports'
  // words: from Cash to Bills waiting.
  const kinds = (written[1]?.[1] ?? "").split(" · ");
  expect(kinds.length).toBeGreaterThanOrEqual(3);
  expect(kinds[0]).toBe("Cash");
  expect(kinds.at(-1)).toBe("Bills waiting");
  for (const kind of kinds) {
    expect([
      "Cash",
      "Result",
      "Over budget",
      "Owners",
      "Bills waiting",
    ]).toContain(kind);
  }
  expect(written[2]?.[1]).toMatch(
    new RegExp(`^Rejected by manager1@example\\.com on ${day}$`),
  );
  const reportTrail = await rows(trail);
  expect(reportTrail.map((row) => row.slice(1))).toEqual([
    ["Board report agent", "Make a board packet", "Proposed"],
    ["system", "Recorded a drafted board report", "Done"],
    ["manager1@example.com", "Rejected a proposal", "Done"],
  ]);
  const reportAddress = new URL(page.url()).pathname;

  // On a telephone: the list and both runs are no wider than the window.
  await page.setViewportSize(SMALL);
  async function fits(where: string) {
    const { document, window } = await widths(page);
    expect(window, where).toBe(SMALL.width);
    expect(document, where).toBeLessThanOrEqual(window);
  }
  await expect(trail.locator("tbody tr")).toHaveCount(3);
  await fits("the report's run");
  await page.goto("/agents");
  await expect(runs).toHaveCount(5);
  await fits("the agents' list");
  await runs.nth(1).getByRole("link").click();
  await expect(page).toHaveURL(/\/agents\/questionnaire-draft:/);
  await expect(steps.locator("tbody tr")).toHaveCount(5);
  await fits("the questionnaire's run");
  await page.goto(reportAddress);
  await expect(steps.locator("tbody tr")).toHaveCount(3);
  await fits("the report's run, loaded afresh");

  // Nothing was sent but the sign-in: no command, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
});
