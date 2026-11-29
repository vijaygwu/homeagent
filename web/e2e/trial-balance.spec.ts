import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed January and February 2025 for
// `assoc-001` and closed both. The association's name is read from the
// world file the loader loaded, which the `e2e` service sees at /repo.
const ADMIN_EMAIL = "admin@example.com";
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";

function associationName(): string {
  const world = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  const association = world.associations.find(
    (entry: { key: string }) => entry.key === ASSOCIATION_KEY,
  );
  return association.name;
}

/**
 * The sum, in whole cents, of amounts as the page writes them: "1,234.56"
 * is 123456 and an empty cell is nothing. The digits are read as they
 * stand: nothing is multiplied or rounded.
 */
function cents(amounts: string[]): number {
  let total = 0;
  for (const amount of amounts) {
    if (amount !== "") {
      expect(amount).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
      total += Number(amount.replace(/[,.]/g, ""));
    }
  }
  return total;
}

// protects=a person can open the closed month's trial balance in a real browser and see it in balance;
// fails_when=any step in L4-17 fails;
// no_claim=Chromium only; one admin user.
test("an admin opens the trial balance of the closed month", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const name = associationName();
  expect(name).toBeTruthy();

  // Sign in as the admin.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // Follow the association's name on the row that holds it: the name is
  // the row's link, and leads to the trial balance.
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name, exact: true }).click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/trial-balance$/);
  // The association's name stands in the header above the tabs, and the
  // page has no line of its own with it.
  await expect(
    page
      .getByRole("region", { name: "Association in view", exact: true })
      .getByRole("heading", { name, exact: true, level: 2 }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Trial balance", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("main").getByRole("heading", { name, exact: true }),
  ).toHaveCount(0);

  // The latest closed month is shown: February 2025, closed and in balance.
  await expect(page.getByLabel("Month")).toHaveValue("2025-02");
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();

  // The month is written in words.
  await expect(page.getByLabel("Month").locator("option:checked")).toHaveText(
    "February 2025",
  );

  // Every account of the chart: 17 in the operating fund, 9 in the reserve,
  // each under the heading of its group, and the five groups in order.
  const operating = page.getByRole("table", { name: "Operating fund" });
  const reserve = page.getByRole("table", { name: "Reserve fund" });
  await expect(operating.locator("tbody tr.account")).toHaveCount(17);
  await expect(reserve.locator("tbody tr.account")).toHaveCount(9);
  const headings = [
    "Assets",
    "Liabilities",
    "Fund balance",
    "Income",
    "Expenses",
  ];
  await expect(operating.locator("tr.group-heading")).toHaveText(headings);
  await expect(reserve.locator("tr.group-heading")).toHaveText(headings);
  await expect(operating.locator("tr.group-total td:nth-child(2)")).toHaveText([
    "Total assets",
    "Total liabilities",
    "Total fund balance",
    "Total income",
    "Total expenses",
  ]);

  // The operating totals row: Code, Account, Opening, Debits, Credits,
  // Closing debit, Closing credit. The two closing totals are equal.
  const totals = operating.locator("tfoot tr td");
  await expect(totals).toHaveCount(7);
  await expect(totals.nth(1)).toHaveText("Total");
  const closingDebit = await totals.nth(5).textContent();
  const closingCredit = await totals.nth(6).textContent();
  expect(closingDebit).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  expect(closingCredit).toBe(closingDebit);
  // The reserve fund's closing totals are equal too.
  const reserveTotals = reserve.locator("tfoot tr td");
  await expect(reserveTotals.nth(1)).toHaveText("Total");
  const reserveDebit = await reserveTotals.nth(5).textContent();
  expect(reserveDebit).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  expect(await reserveTotals.nth(6).textContent()).toBe(reserveDebit);

  // The month after and the month before are a link away.
  const main = page.getByRole("main");
  await main.getByRole("link", { name: "Next month", exact: true }).click();
  await expect(page).toHaveURL(/\?period=2025-03$/);
  await expect(page.getByLabel("Month")).toHaveValue("2025-03");
  await expect(page.getByText("Open", { exact: true })).toBeVisible();
  await main.getByRole("link", { name: "Previous month", exact: true }).click();
  await expect(page).toHaveURL(/\?period=2025-02$/);
  await expect(page.getByLabel("Month")).toHaveValue("2025-02");
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();

  // Reserve cash opens to its entries of February. With every page of
  // them loaded, the Debit cells add up to the row's Debits and the Credit
  // cells to its Credits.
  const account = reserve.locator("tbody tr.account").filter({
    has: page.getByRole("button", { name: "Reserve cash", exact: true }),
  });
  await expect(account).toHaveCount(1);
  const opener = account.getByRole("button", { name: "Reserve cash" });
  await expect(opener).toHaveAttribute("aria-expanded", "false");
  await opener.click();
  await expect(opener).toHaveAttribute("aria-expanded", "true");
  const entries = page.getByRole("table", {
    name: "Entries of 1500 Reserve cash",
  });
  await expect(entries).toBeVisible();
  await expect(entries.locator("thead th")).toHaveText([
    "Day",
    "Entry",
    "Debit",
    "Credit",
    "Posted by",
  ]);
  const more = reserve
    .locator("tr.entries-row")
    .getByRole("button", { name: "Load more", exact: true });
  while ((await more.count()) > 0) {
    const shown = await entries.locator("tbody tr").count();
    await more.click();
    await expect(entries.locator("tbody tr")).not.toHaveCount(shown);
  }
  const lines = entries.locator("tbody tr");
  expect(await lines.count()).toBeGreaterThan(0);
  // Every day is written in words, and is a day of February 2025.
  for (const day of await lines.locator("td:nth-child(1)").allTextContents()) {
    expect(day).toMatch(/^Feb ([1-9]|[12]\d), 2025$/);
  }
  const debits = await lines.locator("td:nth-child(3)").allTextContents();
  const credits = await lines.locator("td:nth-child(4)").allTextContents();
  expect(cents(debits)).toBe(
    cents([(await account.locator("td").nth(3).textContent()) ?? ""]),
  );
  expect(cents(credits)).toBe(
    cents([(await account.locator("td").nth(4).textContent()) ?? ""]),
  );
  // The month moved the account: the sums are not of nothing.
  expect(cents(debits) + cents(credits)).toBeGreaterThan(0);
  // Pressing the name again closes it.
  await opener.click();
  await expect(entries).toHaveCount(0);

  // The next month is still open.
  await page.getByLabel("Month").selectOption("2025-03");
  await expect(page).toHaveURL(/\?period=2025-03$/);
  await expect(page.getByText("Open", { exact: true })).toBeVisible();
  await expect(page.getByText("Closed", { exact: true })).toHaveCount(0);
});
