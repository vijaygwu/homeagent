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
  // The page's own line with the name, in `main`: the header above the
  // tabs has a heading of the same name.
  await expect(
    page.getByRole("main").getByRole("heading", { name, exact: true }),
  ).toBeVisible();

  // The latest closed month is shown: February 2025, closed and in balance.
  await expect(page.getByLabel("Month")).toHaveValue("2025-02");
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();

  // Every account of the chart: 17 in the operating fund, 9 in the reserve.
  const operating = page.getByRole("table", { name: "Operating fund" });
  const reserve = page.getByRole("table", { name: "Reserve fund" });
  await expect(operating.locator("tbody tr")).toHaveCount(17);
  await expect(reserve.locator("tbody tr")).toHaveCount(9);

  // The operating totals row: Code, Account, Opening, Debits, Credits,
  // Closing debit, Closing credit. The two closing totals are equal.
  const totals = operating.locator("tfoot tr td");
  await expect(totals).toHaveCount(7);
  await expect(totals.nth(1)).toHaveText("Total");
  const closingDebit = await totals.nth(5).textContent();
  const closingCredit = await totals.nth(6).textContent();
  expect(closingDebit).toMatch(/^\d{1,3}(,\d{3})*\.\d{2}$/);
  expect(closingCredit).toBe(closingDebit);

  // The next month is still open.
  await page.getByLabel("Month").selectOption("2025-03");
  await expect(page).toHaveURL(/\?period=2025-03$/);
  await expect(page.getByText("Open", { exact: true })).toBeVisible();
  await expect(page.getByText("Closed", { exact: true })).toHaveCount(0);
});
