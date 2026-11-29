import { readFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has replayed January and February 2025 for
// `assoc-001`, adopted the world's budget for 2025, reconciled both of its
// bank accounts for both months and closed them. What the test expects is
// worked out from the two files the replay read, which the `e2e` service
// sees at /repo.
const ADMIN_EMAIL = "admin@example.com";
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
// The last day of the latest closed month. Dates are written YYYY-MM-DD,
// so they compare as text.
const LAST_DAY = "2025-02-28";
// The February figures of `assoc-001`, from the balance sheet table under
// "What the founder should see" in docs/specs/m1-8-budgets-statements.md:
// total assets, which each fund's total liabilities and fund balance equal.
const OPERATING_TOTAL = "265,767.93";
const RESERVE_TOTAL = "831,682.94";

type World = {
  associations: {
    key: string;
    name: string;
    assessment_cents_2025: number;
    reserve_cents_2025: number;
  }[];
  units: { association: string }[];
};

function readWorld(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
}

/** Whole cents as the page writes them: 84945600 is "849,456.00". */
function money(cents: number): string {
  const whole = Math.trunc(cents / 100).toLocaleString("en-US");
  return `${whole}.${String(cents % 100).padStart(2, "0")}`;
}

/** Twelve times the association's units times its 2025 assessment less
 * its reserve share: the annual budget of "Assessments". */
function annualAssessmentBudgetCents(world: World): number {
  const association = world.associations.find(
    (entry) => entry.key === ASSOCIATION_KEY,
  );
  expect(association, "assoc-001 is in world.json").toBeTruthy();
  const units = world.units.filter(
    (unit) => unit.association === ASSOCIATION_KEY,
  ).length;
  const monthly =
    (association?.assessment_cents_2025 ?? 0) -
    (association?.reserve_cents_2025 ?? 0);
  return 12 * units * monthly;
}

/** How many units of the association owe or are in credit at the end of
 * the month: those whose assessments less payments, dated on or before
 * the last day, are not zero. */
function unitsWithABalance(): number {
  const balances = new Map<string, number>();
  const lines = readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8").split("\n");
  for (const line of lines) {
    // An event of the association has its key in the line.
    if (!line.includes(`"${ASSOCIATION_KEY}"`)) {
      continue;
    }
    const event: {
      type: string;
      date: string;
      association: string;
      unit: string;
      amount_cents: number;
    } = JSON.parse(line);
    if (event.association !== ASSOCIATION_KEY || event.date > LAST_DAY) {
      continue;
    }
    const before = balances.get(event.unit) ?? 0;
    if (event.type === "assessment_due") {
      balances.set(event.unit, before + event.amount_cents);
    } else if (event.type === "payment_received") {
      balances.set(event.unit, before - event.amount_cents);
    }
  }
  return [...balances.values()].filter((cents) => cents !== 0).length;
}

/** The section of one fund: headed by the fund's name. */
function fund(page: Page, name: string): Locator {
  return page.getByRole("region", { name, exact: true });
}

// protects=a person can open the four statements of a closed month in a real browser;
// fails_when=any step of L8-20 fails;
// no_claim=Chromium only; one admin user.
test("an admin opens the four statements of the latest closed month", async ({
  page,
}) => {
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const world = readWorld();
  const name =
    world.associations.find((entry) => entry.key === ASSOCIATION_KEY)?.name ??
    "";
  expect(name).toBeTruthy();
  const annualBudget = annualAssessmentBudgetCents(world);
  expect(annualBudget).toBeGreaterThan(0);
  const rows = unitsWithABalance();
  // For seed 1: 5 units owe and 193 are in credit at the end of February.
  expect(rows).toBe(198);

  // Sign in as the admin.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ADMIN_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);

  // Follow the association's name on the row that holds it, and then the
  // tab "Statements".
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  await row.getByRole("link", { name, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Statements", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/statements$/);
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();

  // The latest closed month is shown, February 2025, as a balance sheet:
  // one table with a column for each fund, in balance, with the spec's
  // totals. The four statements are tabs, and the one shown is marked.
  const month = page.getByLabel("Month");
  const tabs = page
    .getByRole("main")
    .getByRole("navigation", { name: "Statement", exact: true });
  const marked = tabs.locator('a[aria-current="page"]');
  const tab = (words: string) =>
    tabs.getByRole("link", { name: words, exact: true });
  await expect(month).toHaveValue("2025-02");
  await expect(marked).toHaveText(["Balance sheet"]);
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(1);
  const sheet = page.getByRole("table", { name: "Balance sheet", exact: true });
  await expect(sheet).toBeVisible();
  await expect(sheet.locator("thead th")).toHaveText([
    "Account",
    "Operating fund",
    "Reserve fund",
    "Total",
  ]);
  // Each fund's total stands in its own column, the operating fund's
  // first: on the row "Total assets" and on the table's last row.
  const totalAssets = sheet
    .locator("tbody tr")
    .filter({ hasText: "Total assets" })
    .locator("td");
  const last = sheet.locator("tfoot td");
  for (const [column, total] of [
    [1, OPERATING_TOTAL],
    [2, RESERVE_TOTAL],
  ] as const) {
    await expect(totalAssets.nth(column)).toHaveText(total);
    await expect(last.nth(column)).toHaveText(total);
  }
  // One verdict for the whole table.
  await expect(page.getByText("In balance", { exact: true })).toHaveCount(1);
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);

  // The income statement, against the budget the replay adopted. The
  // annual budget of Assessments is the figure worked out from world.json.
  await tab("Income statement").click();
  await expect(page).toHaveURL(/period=2025-02&view=income-statement$/);
  const operating = fund(page, "Operating fund").getByRole("table");
  await expect(operating).toBeVisible();
  await expect(
    page.getByText("No budget has been adopted for this year."),
  ).toHaveCount(0);
  const assessments = operating.locator("tbody tr").filter({
    has: page.getByRole("cell", { name: "Assessments", exact: true }),
  });
  await expect(assessments).toHaveCount(1);
  await expect(assessments.locator("td").last()).toHaveText(
    money(annualBudget),
  );

  // Owners' balances by age agree with the books, and the table's body has
  // one row for each unit that owes or is in credit.
  await tab("Owners' balances by age").click();
  await expect(page).toHaveURL(/period=2025-02&view=receivables$/);
  const owners = page.getByRole("table", {
    name: "Owners' balances by age",
    exact: true,
  });
  await expect(owners.locator("tbody tr")).toHaveCount(rows);
  await expect(owners.locator("tfoot tr")).toHaveCount(1);
  await expect(
    page.getByText("Agrees with the books", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Units that owe: 5. Units in credit: 193."),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);

  // Vendors' bills by age: the operating fund agrees with the books, and
  // the reserve fund owes nothing.
  await tab("Vendors' bills by age").click();
  await expect(page).toHaveURL(/period=2025-02&view=payables$/);
  await expect(
    fund(page, "Operating fund").getByText("Agrees with the books", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    fund(page, "Operating fund").locator("tbody tr").first(),
  ).toBeVisible();
  await expect(
    fund(page, "Reserve fund").getByText("Nothing is owed.", { exact: true }),
  ).toBeVisible();
  await expect(fund(page, "Reserve fund").getByRole("table")).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);

  // A reload keeps the month and the statement.
  await page.reload();
  await expect(month).toHaveValue("2025-02");
  await expect(marked).toHaveText(["Vendors' bills by age"]);
  await expect(
    fund(page, "Reserve fund").getByText("Nothing is owed.", { exact: true }),
  ).toBeVisible();
});
