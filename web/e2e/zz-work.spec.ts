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

// protects=W-13: after `make check` the founder finds the board of fifty squares with the one association that has work, that association's bills by kind, and the three runs of the invoice agent with the approved one's steps and trail, each a click from the last;
// fails_when=the board does not hold 50 squares, 49 of them with no books, the square of `assoc-001` does not say "25 waiting" and "Closed through 2025-02", the line of 2 unplaced items is missing, the work of that association is not 1 bill to approve and 24 to pay with twenty shown and "and 4 more", the agents' list is not one Approved and two that need a person, the approved run does not say who approved it, its trail is not the four entries in order, the wrong link of the side navigation is marked on a page, a link of an item leads nowhere, or anything but the sign-in is sent;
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
  await expect(square.locator(".square-state")).toHaveText("25 waiting");
  await expect(square.locator(".square-closed")).toHaveText(
    "Closed through 2025-02",
  );
  await expect(main.locator(".board-counts span")).toHaveText([
    "1 waiting",
    "0 with nothing waiting",
    "49 with no books yet",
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
    "2025-03-10",
    name,
  ]);
  // The first twenty of the bills to pay, oldest first, and how many more.
  const toPay = await rows(cards.nth(1));
  expect(toPay).toHaveLength(21);
  expect(toPay[20]).toEqual(["and 4 more"]);
  const dates = toPay.slice(0, 20).map((row) => row[2] ?? "");
  expect(dates).toEqual([...dates].sort());
  for (const row of toPay.slice(0, 20)) {
    expect(row[2]).toMatch(/^2025-0[12]-\d\d$/);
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
  expect(emails.map((row) => row[2])).toEqual(["2025-03-10", "2025-03-10"]);
  await expect(cards.nth(0).getByRole("link").first()).toHaveAttribute(
    "href",
    "/invoices",
  );

  // The agents: three runs, one Approved and two that need a person.
  await side(page).getByRole("link", { name: "Agents", exact: true }).click();
  await expect(page).toHaveURL(/\/agents$/);
  await expect(heading(page, "Agents")).toBeVisible();
  expect(await marked(page)).toEqual(["Agents"]);
  const runs = main.locator("table.runs tbody tr");
  await expect(runs).toHaveCount(3);
  await expect(runs.locator("td:nth-child(1)")).toHaveText([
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
  expect(found[4]?.[1]).toBe("DEMO-0001 · 2025-03-10 · 1,250.00");
  expect(found[5]?.[1]).toMatch(
    /^Approved by manager1@example\.com on \d{4}-\d\d-\d\d$/,
  );
  await expect(
    main.getByText("Worked out from what the agent recorded.", { exact: true }),
  ).toBeVisible();
  await expect(heading(page, "Trail", 3)).toBeVisible();
  // Oldest first: the proposal, the logging, the bill's recording and the
  // approval.
  const trail = await rows(main.locator("table.audit"));
  expect(trail.map((row) => row.slice(1))).toEqual([
    ["Invoice agent", "record_vendor_invoice", "proposed"],
    ["system", "log_invoice_coding", "executed"],
    ["manager1@example.com", "record_vendor_invoice", "executed"],
    ["manager1@example.com", "approve_proposal", "executed"],
  ]);
  const times = trail.map((row) => row[0] ?? "");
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
  ).toEqual([["system", "log_invoice_coding", "executed"]]);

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
  await expect(runs).toHaveCount(3);
  await fits("the agents' list");
  await runs
    .filter({ has: page.getByRole("cell", { name: "Approved", exact: true }) })
    .getByRole("link")
    .click();
  await expect(main.locator("table.audit tbody tr")).toHaveCount(4);
  await fits("a run");

  expect(made).toEqual(["POST /api/auth/login"]);
});
