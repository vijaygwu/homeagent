import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  associationName,
  associationPath,
  signInAsAdmin,
  watchRequests,
} from "./zz-staff";

// The Bills page and the Trial balance page in the world as `make check`
// leaves it (docs/specs/u2-bills-and-trial-balance.md, U2-24). The file
// runs after those that change the world, as the admin, and issues no
// command: a confirmation is opened and cancelled, and nothing is paid.
//
// What the three figures of the Bills page should be is worked out here
// from the files the world was loaded and replayed from, which the `e2e`
// service sees at /repo, and from nothing the product answers. Two earlier
// browser files change bills of `assoc-001`: `bills.spec.ts` approves and
// pays the first invoice by `seq` that was open at the day the replay went
// through, and `invoice-inbox.spec.ts` records one more bill, of 1,250.00,
// which is open.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const RECORDED_FROM_THE_INBOX_CENTS = 125_000;
const SMALL = { width: 390, height: 844 };

type BillEvent = {
  type: string;
  seq: number;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
  amount_cents?: number;
};

type Figure = { count: number; cents: number };

/** The latest day the association's events were replayed through. */
function replayedThrough(): string {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const days = report
    .filter((run) => run.association === ASSOCIATION_KEY)
    .map((run) => run.through)
    .sort();
  const latest = days[days.length - 1];
  if (!latest) {
    throw new Error("assoc-001 has no run in replay-report.json");
  }
  return latest;
}

/**
 * What waits for a person after the earlier browser files, from the
 * world's own events. To pay: the association's invoices that an approval
 * dated by the day the replay went through names and no payment dated by
 * then. To approve: those no approval names by then, less the first by
 * `seq`, which `bills.spec.ts` has approved and paid, plus the one bill
 * `invoice-inbox.spec.ts` recorded. Dates are written YYYY-MM-DD, so they
 * compare as text.
 */
function expectedFigures(): { toApprove: Figure; toPay: Figure } {
  const through = replayedThrough();
  const events: BillEvent[] = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    // An event of the association has its key in the line.
    .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
    .map((line) => JSON.parse(line))
    .filter(
      (event: BillEvent) =>
        event.association === ASSOCIATION_KEY && event.date <= through,
    );
  const name = (event: BillEvent) => `${event.vendor} ${event.invoice_number}`;
  const named = (type: string) =>
    new Set(events.filter((event) => event.type === type).map(name));
  const approved = named("vendor_bill_approved");
  const paid = named("vendor_payment_issued");
  const invoices = events
    .filter((event) => event.type === "vendor_invoice_received")
    .sort((left, right) => left.seq - right.seq);
  const sum = (bills: BillEvent[]): Figure => ({
    count: bills.length,
    cents: bills.reduce((total, bill) => total + (bill.amount_cents ?? 0), 0),
  });
  const open = invoices.filter(
    (invoice) => !approved.has(name(invoice)) && !paid.has(name(invoice)),
  );
  const stillOpen = sum(open.slice(1));
  return {
    toApprove: {
      count: stillOpen.count + 1,
      cents: stillOpen.cents + RECORDED_FROM_THE_INBOX_CENTS,
    },
    toPay: sum(
      invoices.filter(
        (invoice) => approved.has(name(invoice)) && !paid.has(name(invoice)),
      ),
    ),
  };
}

/**
 * Whole cents as the pages write them: "1,234.56", and "0.00" for zero.
 * The digits are set from the integer's own decimal form.
 */
function moneyText(cents: number): string {
  const digits = String(cents).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${whole}.${digits.slice(-2)}`;
}

/** Whole cents from an amount as the pages write it. */
function centsOf(text: string): number {
  expect(text).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  return Number(text.replace(/[,.]/g, ""));
}

function billsText(count: number): string {
  return count === 1 ? "1 bill" : `${count} bills`;
}

function heading(page: Page, name: string, level = 1): Locator {
  return page.getByRole("heading", { name, exact: true, level });
}

/** One of the three figures at the top of the Bills page, by its name. */
function figure(page: Page, name: string) {
  const part = page
    .locator(".bill-figures dl > div")
    .filter({ has: page.locator("dt", { hasText: new RegExp(`^${name}$`) }) });
  return {
    value: part.locator("dd").first(),
    note: part.locator("dd.figure-note"),
  };
}

/** The rows of the list whose status is Approved, in the list's order. */
function approvedRows(page: Page): Locator {
  return page.locator("table.bills tbody tr").filter({
    has: page.locator(".pill", { hasText: /^To pay$/ }),
  });
}

/**
 * Tick the two approved bills due first, open the confirmation to pay
 * them, and choose a day of March 2025, so that the balance is shown.
 */
async function openConfirmation(page: Page): Promise<Locator> {
  await approvedRows(page).first().waitFor();
  await approvedRows(page).nth(0).getByRole("checkbox").check();
  await approvedRows(page).nth(1).getByRole("checkbox").check();
  await page.getByRole("button", { name: "Pay 2 bills", exact: true }).click();
  const paying = page.locator("section.confirmation");
  await expect(heading(page, "Pay 2 bills", 2)).toBeVisible();
  await paying.getByLabel("Paid on").fill("2025-03-14");
  await expect(
    paying.getByText("Balance in the books on Mar 14, 2025", { exact: true }),
  ).toBeVisible();
  return paying;
}

/**
 * The page stands under the header of its association, as every page of
 * an association does: the header above the tabs shows the name, and the
 * page has no line with the name and no line of links of its own.
 */
async function expectUnderTheHeader(page: Page, where: string) {
  await expect(
    page
      .getByRole("region", { name: "Association in view", exact: true })
      .getByRole("heading", {
        name: associationName(),
        exact: true,
        level: 2,
      }),
    where,
  ).toBeVisible();
  await expect(
    page.getByRole("main").locator("h2.association-name, p.page-links"),
    where,
  ).toHaveCount(0);
}

/** The document is no wider than the window. */
async function expectNoSidewaysScroll(page: Page, where: string) {
  const widths = await page.evaluate(() => ({
    document: document.documentElement.scrollWidth,
    window: window.innerWidth,
  }));
  expect(widths.window, where).toBe(SMALL.width);
  expect(widths.document, where).toBeLessThanOrEqual(widths.window);
}

/** A table's card scrolls sideways: the table is wider than the card. */
async function expectCardScrolls(card: Locator, where: string) {
  expect(
    await card.evaluate((element) => ({
      overflow: getComputedStyle(element).overflowX,
      scrolls: element.scrollWidth > element.clientWidth,
    })),
    where,
  ).toEqual({ overflow: "auto", scrolls: true });
}

// protects=U2-24: after `make check` the Bills page of the first association opens on the bills that need a person, with figures that are the world's own, and a confirmation shows two bills, their total and what the cash account holds before anything is paid;
// fails_when=a figure differs from the one worked out from events.jsonl and replay-report.json, the list is not the bills that wait with the one due first at its head and the one due last at its foot, a paid bill is in view, the confirmation lacks its heading, its two rows, their total or the card of Operating cash, Cancel does not bring the list back with its ticks, or the page sends anything but the sign-in;
// no_claim=Chromium only; the admin; nothing is paid, so that no later reading of the world moves; the balance shown is not held to a figure here: the server's tests hold it to the ledger's rule.
test("the bills that need a person are the world's, and paying asks first", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  const { toApprove, toPay } = expectedFigures();
  // What `make check` leaves: one bill to approve, the one recorded from
  // the inbox, and bills to pay.
  expect(toApprove.count).toBeGreaterThanOrEqual(1);
  expect(toPay.count).toBeGreaterThanOrEqual(2);

  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();

  // The three figures, against the world's files.
  const waiting = {
    count: toApprove.count + toPay.count,
    cents: toApprove.cents + toPay.cents,
  };
  for (const [name, expected] of [
    ["Unpaid", waiting],
    ["To approve", toApprove],
    ["To pay", toPay],
  ] as const) {
    await expect(figure(page, name).value, name).toHaveText(
      moneyText(expected.cents),
    );
    await expect(figure(page, name).note, name).toHaveText(
      billsText(expected.count),
    );
  }
  await expect(page.locator(".bill-figures dt")).toHaveText([
    "Unpaid",
    "To approve",
    "To pay",
    "Overdue",
  ]);

  // The list is those bills and no other: as many rows as wait, none of
  // them paid, the one due first at their head, each with its account.
  await expect(page.getByLabel("Status")).toHaveValue("");
  const rows = page.locator("table.bills tbody tr");
  await expect(rows).toHaveCount(waiting.count);
  await expect(rows.locator(".pill", { hasText: /^Paid$/ })).toHaveCount(0);
  await expect(rows.locator(".pill", { hasText: /^To approve$/ })).toHaveCount(
    toApprove.count,
  );
  await expect(approvedRows(page)).toHaveCount(toPay.count);
  // The bill the inbox's file recorded is the newest and is due last, so
  // its row is the last: its first cell of the bill holds its invoice
  // day, its due day thirty days on, the terms nobody gave and the mark.
  // No clock is set here: the mark is of a day, Apr 9, 2025, that is past
  // on every day this file can run.
  const last = rows.last().locator("td");
  await expect(last.nth(1).locator(".day-line")).toHaveText([
    "Mar 10, 2025",
    "Apr 9, 2025",
  ]);
  await expect(last.nth(1).locator(".terms")).toHaveText("Net 30, the default");
  await expect(last.nth(1).locator(".pill")).toHaveText("Overdue");
  await expect(last.nth(3)).toHaveText("DEMO-0001");
  await expect(last.nth(5)).toHaveText(/^\d{4} \S/);
  await expect(last.nth(7)).toHaveText("1,250.00");
  // The amounts of the rows add up to the first figure.
  const amounts = await rows.locator("td:nth-child(8)").allTextContents();
  expect(amounts.reduce((total, text) => total + centsOf(text), 0)).toBe(
    waiting.cents,
  );
  // Approve and Pay are buttons, each beside the pill of its status.
  await expect(
    rows.last().getByRole("button", { name: "Approve", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Pay", exact: true }),
  ).toHaveCount(toPay.count);
  // No line of links and no line with the name: the header above the tabs
  // names the association, and the three figures stand first under the
  // title.
  await expect(page.locator("p.page-links")).toHaveCount(0);
  await expectUnderTheHeader(page, "the bills");
  await expect(page.locator("main h1 + .bill-figures")).toHaveCount(1);

  // The two approved bills due first, ticked: the confirmation, in the
  // place of the list, with the two rows, their total, and the cash
  // account.
  const chosen = await approvedRows(page)
    .locator("td:nth-child(4)")
    .allTextContents();
  const chosenAmounts = await approvedRows(page)
    .locator("td:nth-child(8)")
    .allTextContents();
  const paying = await openConfirmation(page);
  await expect(page.locator("table.bills")).toHaveCount(0);
  await expect(page.getByLabel("Status")).toHaveCount(0);
  const confirmed = paying.locator("table.confirmation-bills");
  await expect(confirmed.locator("tbody tr")).toHaveCount(2);
  await expect(confirmed.locator("tbody tr td:nth-child(2)")).toHaveText(
    chosen.slice(0, 2),
  );
  const total =
    centsOf(chosenAmounts[0] ?? "") + centsOf(chosenAmounts[1] ?? "");
  await expect(confirmed.locator("tfoot td").first()).toHaveText("Total");
  await expect(confirmed.locator("tfoot td").nth(5)).toHaveText(
    moneyText(total),
  );
  const card = paying.locator(".cash-card");
  await expect(card).toHaveCount(1);
  await expect(card.getByRole("heading", { level: 3 })).toHaveText(
    "Operating cash",
  );
  await expect(card.locator(".cash-bank")).toHaveText("Operating account");
  const lines = card.locator(".cash-line");
  await expect(lines.first().locator("dt")).toHaveText(
    "Balance in the books on Mar 14, 2025",
  );
  const balance = centsOf(
    (await lines.first().locator("dd").textContent()) ?? "",
  );
  await expect(
    card.locator(".cash-line", { hasText: "To pay, 2 bills" }).locator("dd"),
  ).toHaveText(moneyText(total));
  // The balance after is the balance less the two bills, to the cent.
  await expect(card.locator(".cash-after dd")).toHaveText(
    moneyText(balance - total),
  );
  // The balance is shown, so the button may be pressed. It is not: the
  // test pays nothing.
  await expect(
    paying.getByRole("button", { name: "Record 2 payments", exact: true }),
  ).toBeEnabled();

  // Cancel brings the list back, with its ticks.
  await paying.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(paying).toHaveCount(0);
  await expect(rows).toHaveCount(waiting.count);
  await expect(approvedRows(page).nth(0).getByRole("checkbox")).toBeChecked();
  await expect(approvedRows(page).nth(1).getByRole("checkbox")).toBeChecked();
  await expect(
    page.getByRole("button", { name: "Pay 2 bills", exact: true }),
  ).toBeFocused();

  // Nothing was sent but the sign-in: no command, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U2-24 and the look's rule for small windows: a person can read both pages on a telephone, with the list, with a confirmation open and the balance shown, and with an account's entries open: nothing is cut off sideways, and a wide table scrolls inside its card;
// fails_when=at 390 by 844 the document is wider than the window in one of the four states, or a table's card does not scroll;
// no_claim=Chromium only; one size of window; the admin.
test("at 390 by 844 the two pages fit the window in each of their states", async ({
  page,
}) => {
  await page.setViewportSize(SMALL);
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);

  // The Bills page with its list.
  await page.goto(`${under}/bills`);
  await expect(heading(page, "Bills")).toBeVisible();
  await page.locator("table.bills tbody tr").first().waitFor();
  await expectUnderTheHeader(page, "the bills");
  await expect(page.locator(".bill-figures dd").first()).toBeInViewport();
  await expectNoSidewaysScroll(page, "the bills");
  await expectCardScrolls(page.locator(".table-card"), "the bills");

  // With a confirmation open and the balance shown.
  const paying = await openConfirmation(page);
  await expect(paying.locator(".cash-card")).toBeVisible();
  await expectNoSidewaysScroll(page, "the confirmation");
  await expectCardScrolls(paying.locator(".table-card"), "the confirmation");
  // The card of the cash account is as wide as the window allows, and no
  // wider.
  const card = await paying.locator(".cash-card").boundingBox();
  expect((card?.x ?? 0) + (card?.width ?? 0)).toBeLessThanOrEqual(SMALL.width);
  await paying.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(paying).toHaveCount(0);

  // The Trial balance page.
  await page.goto(`${under}/trial-balance?period=2025-02`);
  await expect(heading(page, "Trial balance")).toBeVisible();
  const operating = page.getByRole("table", { name: "Operating fund" });
  await expect(operating).toBeVisible();
  await expectUnderTheHeader(page, "a trial balance");
  await expectNoSidewaysScroll(page, "a trial balance");
  await expectCardScrolls(
    page.locator(".table-card").first(),
    "a trial balance",
  );
  await expect(
    page.getByRole("main").getByRole("link", { name: "Next month" }),
  ).toBeInViewport({ ratio: 1 });

  // With an account's entries open: they stand inside their fund's card
  // and scroll with it.
  await page
    .getByRole("button", { name: "Operating cash", exact: true })
    .click();
  const entries = page.getByRole("table", {
    name: "Entries of 1000 Operating cash",
  });
  await expect(entries.locator("tbody tr").first()).toBeVisible();
  await expectNoSidewaysScroll(page, "an account's entries");
  await expectCardScrolls(
    page.locator(".table-card").first(),
    "an account's entries",
  );
  expect(
    await entries.evaluate(
      (table) =>
        table.closest(".table-card")?.querySelector("caption")?.textContent,
    ),
  ).toBe("Operating fund");

  expect(made).toEqual(["POST /api/auth/login"]);
});

// protects=U2-24 and the look's rule for paper: a printed trial balance holds its groups, their subtotals and each fund's totals, and nothing that is of the screen alone: no entries, though an account was open, no link to another month, no line of links, the month as its words and an account's name as words;
// fails_when=under print media a group's heading, a row of subtotals or a fund's Total is not shown, the row of entries or a link to another month is, the page holds a line of links, the month's field keeps a border, or an account's name keeps a button's colour or weight;
// no_claim=Chromium only; print is checked by the styles a browser computes under print media, not on paper.
test("on paper a trial balance holds its groups and totals, and no entries or links", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  const made = watchRequests(page);
  await signInAsAdmin(page);
  const under = await associationPath(page);
  await page.goto(`${under}/trial-balance?period=2025-02`);
  await expect(heading(page, "Trial balance")).toBeVisible();
  const main = page.getByRole("main");
  const operating = page.getByRole("table", { name: "Operating fund" });
  const name = page.getByRole("button", {
    name: "Operating cash",
    exact: true,
  });
  await name.click();
  const entries = page.getByRole("table", {
    name: "Entries of 1000 Operating cash",
  });
  const links = [
    main.getByRole("link", { name: "Previous month", exact: true }),
    main.getByRole("link", { name: "Next month", exact: true }),
  ];
  const month = page.getByLabel("Month");

  // On a screen: the entries and the two links are shown, the month is a
  // field with a border, and the account's name is a button of the
  // primary colour.
  await expect(entries.locator("tbody tr").first()).toBeVisible();
  for (const link of links) {
    await expect(link).toBeVisible();
  }
  const look = (element: Locator) =>
    element.evaluate((node) => {
      const style = getComputedStyle(node);
      const cell = getComputedStyle(node.closest("td") ?? node);
      return {
        border: style.borderTopWidth,
        sameColour: style.color === cell.color,
        sameWeight: style.fontWeight === cell.fontWeight,
      };
    });
  expect((await look(month)).border).toBe("1px");
  expect(await look(name)).toMatchObject({ sameColour: false });

  // On a screen the month's links and its field stand first under the
  // title, and the association's name in the header above the tabs.
  await expectUnderTheHeader(page, "a trial balance on a screen");
  await expect(page.locator("main h1 + .filters")).toHaveCount(1);
  const header = page.getByRole("region", {
    name: "Association in view",
    exact: true,
  });
  await expect(
    header.getByRole("link", { name: "Change association", exact: true }),
  ).toBeVisible();

  // On paper.
  await page.emulateMedia({ media: "print" });
  await expect(page.locator("header.app-header")).toBeHidden();
  await expect(heading(page, "Trial balance")).toBeVisible();
  // The name is the header's, which prints the name alone: not its link
  // to another association. The page has no line of its own with it.
  await expectUnderTheHeader(page, "a trial balance on paper");
  await expect(
    header.getByRole("link", { name: "Change association", exact: true }),
  ).toBeHidden();
  // Its groups, their subtotals and the fund's totals.
  const headings = operating.locator("tr.group-heading");
  await expect(headings).toHaveText([
    "Assets",
    "Liabilities",
    "Fund balance",
    "Income",
    "Expenses",
  ]);
  for (let index = 0; index < 5; index += 1) {
    await expect(headings.nth(index)).toBeVisible();
    await expect(operating.locator("tr.group-total").nth(index)).toBeVisible();
  }
  await expect(operating.locator("tbody tr.account")).toHaveCount(17);
  await expect(operating.locator("tfoot tr")).toBeVisible();
  await expect(main.getByText("In balance", { exact: true })).toBeVisible();
  // No row of entries, though the account is open, no link to another
  // month and no line of links.
  await expect(name).toHaveAttribute("aria-expanded", "true");
  await expect(operating.locator("tr.entries-row")).toHaveCount(1);
  await expect(operating.locator("tr.entries-row")).toBeHidden();
  await expect(entries).toBeHidden();
  for (const link of links) {
    await expect(link).toBeHidden();
  }
  await expect(page.locator("p.page-links")).toHaveCount(0);
  // The month is drawn as its words, with its state beside it.
  await expect(month).toBeVisible();
  await expect(month.locator("option:checked")).toHaveText("February 2025");
  expect((await look(month)).border).toBe("0px");
  expect(
    await month.evaluate((node) => getComputedStyle(node).appearance),
  ).toBe("none");
  await expect(main.locator(".period-status")).toHaveText("Closed");
  // An account's name is drawn as words: the colour and the weight of the
  // cell it stands in.
  expect(await look(name)).toEqual({
    border: "0px",
    sameColour: true,
    sameWeight: true,
  });
  // And the fund's card is no card.
  expect(
    await page
      .locator(".table-card")
      .first()
      .evaluate((card) => {
        const style = getComputedStyle(card);
        return [style.overflowX, style.boxShadow, style.borderTopWidth];
      }),
  ).toEqual(["visible", "none", "0px"]);

  await page.emulateMedia({ media: "screen" });
  await expect(entries).toBeVisible();
  expect(made).toEqual(["POST /api/auth/login"]);
});
