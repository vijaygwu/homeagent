import { readFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed January and February 2025 for
// `assoc-001`, reconciled both of its bank accounts for both months and
// closed them. The association's name is read from the world file the
// loader loaded, which the `e2e` service sees at /repo.
const ADMIN_EMAIL = "admin@example.com";
const WORLD_FILE = "/repo/var/world/seed-1-full/world.json";
const ASSOCIATION_KEY = "assoc-001";
// The February figures of `assoc-001`, from the table of reconciliations
// under "What the founder should see" in
// docs/specs/m1-7-bank-reconciliation.md, as the rows of the sum: the
// statement's closing balance, the deposits in transit, the outstanding
// payments, the adjusted bank balance, which is the first plus the second
// less the third and equals the fifth, the balance in the books, and the
// difference.
const OPERATING_FEBRUARY = [
  "263,276.34",
  "12,492.00",
  "11,735.41",
  "264,032.93",
  "264,032.93",
  "0.00",
];
const RESERVE_FEBRUARY = [
  "836,775.35",
  "0.00",
  "5,092.41",
  "831,682.94",
  "831,682.94",
  "0.00",
];
const SUMMARY_LABELS = [
  "Statement closing balance",
  "Plus deposits in transit",
  "Less outstanding payments",
  "Adjusted bank balance",
  "Balance in the books",
  "Difference",
];

function associationName(): string {
  const world = JSON.parse(readFileSync(WORLD_FILE, "utf8"));
  const association = world.associations.find(
    (entry: { key: string }) => entry.key === ASSOCIATION_KEY,
  );
  return association.name;
}

/** The six rows of the sum: their words and their figures, in order. */
async function expectSummary(page: Page, figures: string[]) {
  const sum = page.getByRole("table", { name: "Reconciliation", exact: true });
  await expect(sum.locator("tr td:first-child")).toHaveText(SUMMARY_LABELS);
  await expect(sum.locator("tr td.number")).toHaveText(figures);
}

// protects=a person can open a reconciled month in a real browser and see that it agrees;
// fails_when=any step of L7-21 fails;
// no_claim=Chromium only; one admin user.
test("an admin opens the reconciliation of the latest closed month", async ({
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

  // Follow the association's name on the row that holds it, and then the
  // tab "Bank".
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Bank", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/bank$/);
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();

  // The latest closed month is shown, February 2025, for the operating
  // account: reconciled and in balance, with the figures of the spec.
  const account = page.getByLabel("Account");
  const month = page.getByLabel("Month");
  await expect(month).toHaveValue("2025-02");
  await expect(account.locator("option")).toHaveText([
    "Operating account",
    "Reserve account",
  ]);
  await expect(account.locator("option:checked")).toHaveText(
    "Operating account",
  );
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  await expect(page.getByText("Reconciled", { exact: true })).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expectSummary(page, OPERATING_FEBRUARY);
  // Every one of the statement's 78 lines is matched: the table lists
  // them all, and the counts above it say that none is left.
  const statement = page.getByRole("table", { name: "Statement" });
  await expect(statement.locator("tbody tr")).toHaveCount(78);
  const counts = page.locator(".line-counts");
  await expect(counts.locator("dt")).toHaveText([
    "Lines of the statement",
    "Matched",
    "Not matched",
  ]);
  await expect(counts.locator("dd")).toHaveText(["78", "78", "0"]);
  // Six checks and one bank transfer have not reached the bank.
  await expect(
    page
      .getByRole("table", { name: "Outstanding payments" })
      .locator("tbody tr"),
  ).toHaveCount(7);

  // The reserve account, for the same month, is in balance as well.
  await account.selectOption({ label: "Reserve account" });
  await expect(page).toHaveURL(/account=[0-9a-f-]{36}&period=2025-02$/);
  await expect(account.locator("option:checked")).toHaveText("Reserve account");
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();
  await expect(page.getByText("Reconciled", { exact: true })).toBeVisible();
  await expectSummary(page, RESERVE_FEBRUARY);
  await expect(statement.locator("tbody tr")).toHaveCount(3);

  // March is open and has no statement yet.
  await month.selectOption("2025-03");
  await expect(page).toHaveURL(/period=2025-03$/);
  await expect(page.getByText("No statement for this month.")).toBeVisible();
  await expect(page.getByText("Open", { exact: true })).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toHaveCount(0);
});
