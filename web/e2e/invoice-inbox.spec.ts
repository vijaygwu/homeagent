import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

// The synthetic company at full scale for seed 1, after
// scripts/check_month_close.sh has closed January and February of
// `assoc-001` and scripts/check_invoice_inbox.sh has taken in three
// hand-written emails dated 2025-03-10 and coded them with the stand-in
// model, which calls nothing: one became a proposal and two need a person.
// The test approves that proposal, so it passes once for each database
// `make check` builds. It runs after bills.spec.ts, which counts the open
// bills of the same association: see playwright.config.ts.
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-001";
const MANAGER_EMAIL = "manager1@example.com";
const INVOICE_NUMBER = "DEMO-0001";
// The columns of the inbox's list and of the bills table that are read.
// The inbox's list has seven columns, and the status is the seventh. A
// manager's bills have a column of ticks and one for the account, so the
// status is the ninth cell.
const INBOX_STATUS_COLUMN = 6;
const BILL_STATUS_COLUMN = 8;

type World = {
  associations: { key: string; name: string }[];
  vendors: { key: string; name: string }[];
};

function world(): World {
  return JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
}

/** The name of `assoc-001`, and of the world's first vendor in key order. */
function names(): { association: string; vendor: string } {
  const { associations, vendors } = world();
  const association = associations.find(
    (entry) => entry.key === ASSOCIATION_KEY,
  );
  const [vendor] = [...vendors].sort((left, right) =>
    left.key < right.key ? -1 : 1,
  );
  expect(association, "assoc-001 is in world.json").toBeTruthy();
  expect(vendor, "the world has a vendor").toBeTruthy();
  return { association: association?.name ?? "", vendor: vendor?.name ?? "" };
}

// protects=a manager can approve the agent's coding in a real browser and find the bill;
// fails_when=any step of A1-20 fails;
// no_claim=Chromium only; the stand-in model.
test("a manager approves the agent's coding and finds the bill", async ({
  page,
}) => {
  expect(process.env.HA_STAFF_PASSWORD, "HA_STAFF_PASSWORD").toBeTruthy();
  const { association, vendor } = names();
  const posted: string[] = [];
  page.on("request", (request) => {
    const command = /\/api\/commands\/([a-z_]+)$/.exec(request.url());
    if (request.method() === "POST" && command) {
      posted.push(command[1] ?? "");
    }
  });

  // As the manager: open the invoice inbox.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(MANAGER_EMAIL);
  await page.getByLabel("Password").fill(process.env.HA_STAFF_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  // By the side navigation: the associations page has no line of links.
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Invoice inbox", exact: true })
    .click();
  await expect(page).toHaveURL(/\/invoices$/);
  await expect(
    page.getByRole("heading", { name: "Invoice inbox" }),
  ).toBeVisible();

  // Three emails are listed, one Proposed and two Needs a person.
  const rows = page.locator(".emails tbody tr");
  await expect(rows).toHaveCount(3);
  await expect(page.getByRole("button", { name: "Load more" })).toHaveCount(0);
  const statuses = rows.locator(`td:nth-child(${INBOX_STATUS_COLUMN + 1})`);
  await expect(statuses.filter({ hasText: /^To decide$/ })).toHaveCount(1);
  await expect(statuses.filter({ hasText: /^Needs a person$/ })).toHaveCount(2);

  // Open the proposed one: the body and the proposed association, vendor
  // and amount are shown.
  const proposed = rows.filter({
    has: page.getByRole("cell", { name: "To decide", exact: true }),
  });
  // By its subject, which is the row's link, `a.row-link`: the email has
  // an address of its own. The row holds a second link, in the mark that
  // names the other email of the same sender and invoice number.
  await proposed.locator("a.row-link").click();
  await expect(page).toHaveURL(/\/invoices\/[0-9a-f-]{36}$/);
  const detail = page.locator(".inbox-detail");
  const body = detail.locator(".email-body");
  await expect(body).toContainText(`Bill to: ${association}`);
  await expect(body).toContainText(`Invoice number: ${INVOICE_NUMBER}`);
  await expect(body).toContainText("Amount due: $1,250.00");
  const field = (term: string) =>
    detail.locator("dt", { hasText: new RegExp(`^${term}$`) }).locator("+ dd");
  await expect(field("Association")).toHaveText(association);
  await expect(field("Vendor")).toHaveText(vendor);
  await expect(field("Amount")).toHaveText("1,250.00");
  await expect(field("Invoice number")).toHaveText(INVOICE_NUMBER);
  await expect(field("Proposed by")).toHaveText("Invoice agent");
  await expect(field("Status")).toHaveText("To decide");

  // Approve it: its status is Approved in the pane, and nothing more is
  // offered. The list holds what is not finished, so the approved email
  // has left it: the two that need a person are left.
  await detail.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(field("Status")).toHaveText("Approved");
  await expect(detail.getByRole("alert")).toHaveCount(0);
  await expect(
    detail.getByRole("button", { name: "Approve", exact: true }),
  ).toHaveCount(0);
  await expect(rows).toHaveCount(2);
  await expect(statuses.filter({ hasText: /^Needs a person$/ })).toHaveCount(2);
  await expect(statuses.filter({ hasText: /^To decide$/ })).toHaveCount(0);
  // Under "All" it is a row of the list again, and reads Approved.
  await page.getByLabel("Status").selectOption({ label: "All" });
  await expect(rows).toHaveCount(3);
  await expect(statuses.filter({ hasText: /^Approved$/ })).toHaveCount(1);
  await expect(statuses.filter({ hasText: /^To decide$/ })).toHaveCount(0);
  expect(posted).toEqual(["approve_proposal"]);

  // The bills page of `assoc-001` lists that invoice as Open.
  // The inbox has no link to the associations of its own: the side
  // navigation has it.
  await expect(
    page
      .getByRole("main")
      .getByRole("link", { name: "Associations", exact: true }),
  ).toHaveCount(0);
  await page
    .getByRole("navigation", { name: "Main", exact: true })
    .getByRole("link", { name: "Associations", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations$/);
  const row = page.locator("tbody tr").filter({
    has: page.getByRole("cell", { name: association, exact: true }),
  });
  await expect(row).toHaveCount(1);
  // Into the association by its name, the row's link, and to its bills by
  // the tab.
  await row.getByRole("link", { name: association, exact: true }).click();
  await page
    .getByRole("navigation", { name: "Association", exact: true })
    .getByRole("link", { name: "Bills", exact: true })
    .click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/bills$/);
  await expect(page.getByRole("heading", { name: "Bills" })).toBeVisible();
  const bills = page.locator("tbody tr");
  const bill = bills.filter({
    has: page.getByRole("cell", { name: INVOICE_NUMBER, exact: true }),
  });
  await expect(bills.first()).toBeVisible();
  while ((await bill.count()) === 0) {
    const shown = await bills.count();
    // With no further page the bill is not in the list, and this fails.
    await page.getByRole("button", { name: "Load more" }).click();
    await expect(bills).not.toHaveCount(shown);
  }
  await expect(bill).toHaveCount(1);
  await expect(bill.locator("td").nth(BILL_STATUS_COLUMN)).toHaveText(
    "To approve",
  );
  await expect(
    bill.getByRole("cell", { name: vendor, exact: true }),
  ).toBeVisible();
});
