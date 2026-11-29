import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { type Browser, expect, type Page, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed the events of `assoc-001`
// through a day and closed that month. The test reads the files the replay
// read, which the `e2e` service sees at /repo, and names from them one bill
// that the replay left open. It works that bill from open to paid, so it
// passes once for each database `make check` builds.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const MANAGER_EMAIL = "manager1@example.com";
const ACCOUNTANT_EMAIL = "accountant1@example.com";
// The columns of the bills table that the test reads, for a person who is
// shown the column of ticks: the tick, the invoice date, the vendor, the
// invoice number, the description, the account, the fund and the amount
// stand before the status.
const STATUS_COLUMN = 8;
const ACTION_COLUMN = 9;
const VERSION_4_UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

type WorldEvent = {
  type: string;
  seq: number;
  date: string;
  association: string;
  vendor: string;
  invoice_number: string;
};

function associationName(): string {
  const world = JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
  const association = world.associations.find(
    (entry: { key: string }) => entry.key === ASSOCIATION_KEY,
  );
  return association.name;
}

/** `T`: the latest day the association's events were replayed through. */
function replayedThrough(): string {
  const report: { association: string; through: string }[] = JSON.parse(
    readFileSync(`${WORLD_DIR}/replay-report.json`, "utf8"),
  );
  const days = report
    .filter((run) => run.association === ASSOCIATION_KEY)
    .map((run) => run.through)
    .sort();
  const latest = days[days.length - 1];
  expect(latest, "assoc-001 has a run in replay-report.json").toBeTruthy();
  return latest ?? "";
}

/** The invoice numbers of the bills the replay left open, in `seq` order:
 * the association's invoices dated on or before `through` that no approval
 * dated on or before `through` names. The first is the bill the test
 * works. Dates are written YYYY-MM-DD, so they compare as text. */
function openInvoiceNumbers(through: string): string[] {
  const events: WorldEvent[] = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8")
    .split("\n")
    // An event of the association has its key in the line.
    .filter((line) => line.includes(`"${ASSOCIATION_KEY}"`))
    .map((line) => JSON.parse(line))
    .filter(
      (event: WorldEvent) =>
        event.association === ASSOCIATION_KEY && event.date <= through,
    );
  const approved = new Set(
    events
      .filter((event) => event.type === "vendor_bill_approved")
      .map((event) => `${event.vendor} ${event.invoice_number}`),
  );
  const open = events
    .filter(
      (event) =>
        event.type === "vendor_invoice_received" &&
        !approved.has(`${event.vendor} ${event.invoice_number}`),
    )
    .sort((left, right) => left.seq - right.seq);
  expect(
    open.length,
    "an invoice with no approval by that day",
  ).toBeGreaterThan(0);
  return open.map((event) => event.invoice_number);
}

/** The `day`th day of the month after the month of `through`. */
function dayOfNextMonth(through: string, day: number): string {
  const year = Number(through.slice(0, 4));
  const month = Number(through.slice(5, 7));
  const next = month === 12 ? [year + 1, 1] : [year, month + 1];
  return [
    String(next[0]),
    String(next[1]).padStart(2, "0"),
    String(day).padStart(2, "0"),
  ].join("-");
}

/** Sign in on a page of its own and open the association's bills. Every
 * command the page posts is added to `posted`. */
async function openBills(
  browser: Browser,
  email: string,
  name: string,
  posted: { command: string; idempotency_key: string }[],
): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push({
        command: command[1] ?? "",
        idempotency_key: request.postDataJSON().idempotency_key,
      });
    }
  });
  await page.goto("/signin");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  const association = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(association).toHaveCount(1);
  // Into the association by its name, the row's link, and to its bills by
  // the tab.
  await association.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Bills", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/bills$/);
  await expect(page.getByRole("heading", { name: "Bills" })).toBeVisible();
  return page;
}

/** The row of the bill with that invoice number, pressing "Load more"
 * until it is shown. */
async function billRow(page: Page, invoiceNumber: string) {
  const rows = page.locator("tbody tr");
  const row = rows.filter({
    has: page.getByRole("cell", { name: invoiceNumber, exact: true }),
  });
  await expect(rows.first()).toBeVisible();
  while ((await row.count()) === 0) {
    const shown = await rows.count();
    // With no further page the bill is not in the list, and this fails.
    await page.getByRole("button", { name: "Load more" }).click();
    await expect(rows).not.toHaveCount(shown);
  }
  await expect(row).toHaveCount(1);
  return row;
}

// protects=a manager can approve and an accountant can pay a bill in a real browser;
// fails_when=any step of L6-20 fails;
// no_claim=Chromium only; one bill each.
test("a manager approves a bill and an accountant pays it", async ({
  browser,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const name = associationName();
  expect(name).toBeTruthy();
  const through = replayedThrough();
  const openInvoices = openInvoiceNumbers(through);
  const invoiceNumber = openInvoices[0] ?? "";
  const approvedOn = dayOfNextMonth(through, 1);
  const paidOn = dayOfNextMonth(through, 3);
  const posted: { command: string; idempotency_key: string }[] = [];

  // As the manager: the bill is open, and is approved on the first day of
  // the month after the replay's last day.
  const manager = await openBills(browser, MANAGER_EMAIL, name, posted);
  const toApprove = await billRow(manager, invoiceNumber);
  await expect(toApprove.locator("td").nth(STATUS_COLUMN)).toHaveText(
    "To approve",
  );
  // Approve opens the confirmation in the place of the list. Cancel
  // closes it, and no command was sent.
  const approving = manager.locator("section.confirmation");
  await toApprove.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(
    approving.getByRole("heading", { name: "Approve 1 bill", exact: true }),
  ).toBeVisible();
  await expect(manager.locator("table.bills")).toHaveCount(0);
  await approving.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(approving).toHaveCount(0);
  expect(posted).toEqual([]);
  // Opened again, with the day set, Record approval leaves the bill
  // approved.
  await toApprove.getByRole("button", { name: "Approve", exact: true }).click();
  await approving.getByLabel("Approved on").fill(approvedOn);
  await approving.getByRole("button", { name: "Record approval" }).click();
  await expect(approving).toHaveCount(0);
  await expect(
    manager.getByText("1 bill approved.", { exact: true }),
  ).toBeVisible();
  await expect(toApprove.locator("td").nth(STATUS_COLUMN)).toHaveText("To pay");
  await expect(toApprove.getByRole("alert")).toHaveCount(0);
  // A manager may approve and may not pay: with every bill of the list
  // shown, the approved ones among them, no row offers Pay.
  const loadMore = manager.getByRole("button", { name: "Load more" });
  while ((await loadMore.count()) > 0) {
    const shown = await manager.locator("tbody tr").count();
    await loadMore.click();
    await expect(manager.locator("tbody tr")).not.toHaveCount(shown);
  }
  // Every other bill the replay left open still offers Approve, and no
  // other row does. After January alone that is four rows; after January
  // and February it is none, because one bill was open at the end of
  // February and it is the one just approved.
  await expect(
    manager.getByRole("button", { name: "Approve", exact: true }),
  ).toHaveCount(openInvoices.length - 1);
  await expect(
    manager.locator("tbody tr").filter({ hasText: "To pay" }).first(),
  ).toBeVisible();
  await expect(
    manager.getByRole("button", { name: "Pay", exact: true }),
  ).toHaveCount(0);
  await manager.context().close();

  // As the accountant: the same bill is approved, and is paid by bank
  // transfer on the third day of that month.
  const accountant = await openBills(browser, ACCOUNTANT_EMAIL, name, posted);
  const toPay = await billRow(accountant, invoiceNumber);
  await expect(toPay.locator("td").nth(STATUS_COLUMN)).toHaveText("To pay");
  // Pay opens the confirmation. With the day, the method and a reference,
  // the card of Operating cash shows what the books hold on that day, and
  // only then is Record payment pressed.
  const paying = accountant.locator("section.confirmation");
  await toPay.getByRole("button", { name: "Pay", exact: true }).click();
  await expect(
    paying.getByRole("heading", { name: "Pay 1 bill", exact: true }),
  ).toBeVisible();
  const record = paying.getByRole("button", { name: "Record payment" });
  await expect(record).toBeDisabled();
  await paying.getByLabel("Paid on").fill(paidOn);
  await paying.getByLabel("Method").selectOption("Bank transfer");
  await paying.getByLabel("Reference").fill(`E2E-${randomUUID()}`);
  const cash = paying.locator(".cash-card").filter({
    has: accountant.getByRole("heading", { name: "Operating cash" }),
  });
  await expect(cash).toHaveCount(1);
  const balance = cash.locator(".cash-line").first();
  // The day of payment in words: the third day of a month.
  await expect(balance.locator("dt")).toHaveText(
    /^Balance in the books on [A-Z][a-z]{2} 3, 20\d\d$/,
  );
  await expect(balance.locator("dd")).toHaveText(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  await expect(record).toBeEnabled();
  await record.click();
  // The bill is no longer among those that need a person, and nothing was
  // refused.
  await expect(paying).toHaveCount(0);
  await expect(
    accountant.getByText("1 bill paid.", { exact: true }),
  ).toBeVisible();
  await expect(accountant.getByRole("alert")).toHaveCount(0);
  await expect(toPay).toHaveCount(0);
  // Under Paid it is paid, and offers nothing more.
  await accountant.getByLabel("Status").selectOption("Paid");
  await expect(accountant).toHaveURL(/\?status=paid$/);
  const paid = await billRow(accountant, invoiceNumber);
  await expect(paid.locator("td").nth(STATUS_COLUMN)).toHaveText("Paid");
  await expect(paid.locator("td").nth(ACTION_COLUMN)).toBeEmpty();
  await accountant.context().close();

  // One command each, under a key the page made. The page is served over
  // plain HTTP from another host, where the browser has no
  // crypto.randomUUID: the keys are the page's own version 4 UUIDs.
  expect(posted.map((request) => request.command)).toEqual([
    "approve_vendor_bill",
    "pay_vendor_bill",
  ]);
  for (const request of posted) {
    expect(request.idempotency_key).toMatch(VERSION_4_UUID);
  }
  expect(posted[0]?.idempotency_key).not.toBe(posted[1]?.idempotency_key);
});
