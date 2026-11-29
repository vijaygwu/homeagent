import { mkdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";

// The close desk, in a real browser, against the real server
// (docs/specs/m4-5-1-close-desk.md): an accountant closes a month with one
// press.
//
// It runs alone, by `playwright.close.config.ts`, after every file under
// `e2e/` and after scripts/check_close_desk.sh has replayed January 2025 of
// `assoc-003`, adopted its budget for 2025, taken in its two statements and
// prepared its close: seven proposals that wait. The test approves them,
// and a month cannot be reopened: like the other browser tests that issue
// commands it passes once for each database `make check` builds.
//
// What the page must show is read from the world's own files, apart from
// the product: the two statements of the month from events.jsonl.
const ACCOUNTANT_EMAIL = "accountant1@example.com";
const WORLD_DIR = "/repo/var/world/seed-1-full";
const ASSOCIATION_KEY = "assoc-003";
const PERIOD = "2025-01";
const MONTH = "January 2025";
const LOOK_DIR = "/repo/var/look";
// The two photographs this file writes, numbered after the others'.
const WAITING = "28-close-desk-waiting";
const CLOSED = "29-close-desk-closed";
// The four words of the desk's summary. The Bank page has the same words:
// the first two in its sum, and the other two as the headings of its lists.
const SUMMARY_LABELS = [
  "Statement closing balance",
  "Balance in the books",
  "Deposits in transit",
  "Outstanding payments",
];
const STEPS = [
  "Match the statement by rule",
  "Record the fee",
  "Reconcile the account",
  "Match the statement by rule",
  "Record the interest",
  "Reconcile the account",
  "Close the month",
];

test.use({ viewport: { width: 1440, height: 960 } });

type WorldEvent = {
  type: string;
  association: string;
  account?: string;
  period?: string;
  date: string;
  kind?: string;
  amount_cents?: number;
  closing_balance_cents?: number;
};

/** One of the month's two statements, as the world's file has it. */
type Statement = {
  closing: string;
  lines: number;
  // The amount of its one fee, or of its one interest line.
  item: string;
};

/** Integer cents as the screens write them: "1,234.56". */
function amount(cents: number): string {
  const digits = String(cents).padStart(3, "0");
  const whole = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${whole}.${digits.slice(-2)}`;
}

/** The name of `assoc-003`, from the world file the loader loaded. */
function associationName(): string {
  const world = JSON.parse(readFileSync(`${WORLD_DIR}/world.json`, "utf8"));
  const association = world.associations.find(
    (entry: { key: string }) => entry.key === ASSOCIATION_KEY,
  );
  return association.name;
}

/** January's statement of one account of `assoc-003`, from events.jsonl:
 * its closing balance, the number of its lines, and the amount of its one
 * line of `kind`. */
function statementOf(account: string, kind: string): Statement {
  const events: WorldEvent[] = [];
  for (const line of readFileSync(`${WORLD_DIR}/events.jsonl`, "utf8").split(
    "\n",
  )) {
    // An event of the association has its key in the line.
    if (!line.includes(`"${ASSOCIATION_KEY}"`)) {
      continue;
    }
    const event: WorldEvent = JSON.parse(line);
    if (event.association === ASSOCIATION_KEY && event.account === account) {
      events.push(event);
    }
  }
  const statements = events.filter(
    (event) => event.type === "bank_statement" && event.period === PERIOD,
  );
  expect(statements, `${account} has one statement of ${PERIOD}`).toHaveLength(
    1,
  );
  const lines = events.filter(
    (event) =>
      event.type === "bank_transaction" && event.date.slice(0, 7) === PERIOD,
  );
  const items = lines.filter((event) => event.kind === kind);
  expect(items, `${account} has one ${kind} line`).toHaveLength(1);
  return {
    closing: amount(statements[0]?.closing_balance_cents ?? 0),
    lines: lines.length,
    item: amount(items[0]?.amount_cents ?? 0),
  };
}

/** The card of the month's first preparation. */
function card(page: Page): Locator {
  return page.getByRole("region", {
    name: `${MONTH}, preparation 1`,
    exact: true,
  });
}

/** The section of one bank account of the month that waits. */
function account(page: Page, name: string): Locator {
  return page.getByRole("region", { name, exact: true });
}

/** Photograph the whole page into var/look/ under `name`, over what is
 * there, and hold that the file was written in this run and is not empty. */
async function photograph(page: Page, name: string, since: number) {
  mkdirSync(LOOK_DIR, { recursive: true });
  const path = `${LOOK_DIR}/${name}.png`;
  // An older run's file is taken away first, so that a photograph that
  // could not be written is not mistaken for one that was.
  rmSync(path, { force: true });
  // From the page's top: the side navigation stays where the window is,
  // and a press at the foot of the page has moved the window there.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path, fullPage: true });
  const written = statSync(path);
  expect(written.size, name).toBeGreaterThan(0);
  expect(written.mtimeMs, name).toBeGreaterThanOrEqual(since);
}

// protects=an accountant closes a month in a real browser with one press: the desk shows what the month's statements come to as the world's files have them, the seven prepared steps and what stops the close, and after the press the month is reconciled, in balance and closed on the pages that read the books;
// fails_when=the month is not waiting with seven proposed steps, a closing balance, a number of lines or the amount of the fee or of the interest is not the file's, an account is not in balance, another number of conditions than two stops the close, the press sends anything but seven `approve_proposal`, the card does not read "Closed", the Bank page is not "Reconciled" and "In balance" for both accounts of 2025-01, the trial balance of 2025-01 is not "Closed", or one of the two photographs was not written in this run;
// no_claim=Chromium only, at one size of window; `assoc-003` of seed 1 at full scale, one month; that the books are right to the cent is scripts/check_close_desk_closed.sh's, with the two oracles; how the page looks is judged by eye from the photographs.
test("an accountant closes a month from the close desk with one press", async ({
  page,
}) => {
  const started = Date.now() - 1000;
  const password = process.env.HA_STAFF_PASSWORD;
  expect(password, "HA_STAFF_PASSWORD must be set").toBeTruthy();
  const name = associationName();
  expect(name, "assoc-003 is in world.json").toBeTruthy();
  const operating = statementOf("operating", "fee");
  const reserve = statementOf("reserve", "interest");
  // Every request that is not a GET, as "METHOD /path".
  const made: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") {
      made.push(`${request.method()} ${new URL(request.url()).pathname}`);
    }
  });

  // Sign in as the accountant, and open Close of the association: by its
  // name in the list, and then by its tab.
  await page.goto("/signin");
  await page.getByLabel("Email").fill(ACCOUNTANT_EMAIL);
  await page.getByLabel("Password").fill(password ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/associations$/);
  const row = page
    .locator("tbody tr")
    .filter({ has: page.getByRole("cell", { name, exact: true }) });
  await expect(row).toHaveCount(1);
  // The list, before the close: the association has books and no closed
  // month.
  await expect(row.locator("td").nth(5)).toHaveText("No month closed");
  await row.getByRole("link", { name, exact: true }).click();
  await expect(page).toHaveURL(/\/associations\/[0-9a-f-]{36}\/trial-balance$/);
  const under = new URL(page.url()).pathname.replace(/\/trial-balance$/, "");
  const tabs = page.getByRole("navigation", {
    name: "Association",
    exact: true,
  });
  await tabs.getByRole("link", { name: "Close", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`${under}/close$`));
  await expect(
    page.getByRole("heading", { name: "Close desk", exact: true, level: 1 }),
  ).toBeVisible();
  await expect(
    tabs.getByRole("link", { name: "Close", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  // The header above the tabs names the association and says how its books
  // stand; the page itself has no line of links and names no association.
  const header = page.getByRole("region", {
    name: "Association in view",
    exact: true,
  });
  await expect(
    header.getByRole("heading", { name, exact: true }),
  ).toBeVisible();
  await expect(header).toContainText("No month closed");
  await expect(header).toContainText(`Open from ${MONTH}`);
  const main = page.getByRole("main");
  await expect(main.locator(".page-links")).toHaveCount(0);
  await expect(main.getByRole("heading", { name, exact: true })).toHaveCount(0);

  // January 2025 waits: the month under its name, and its card.
  await expect(
    page.getByRole("region", { name: MONTH, exact: true }),
  ).toBeVisible();
  const waiting = card(page);
  await expect(waiting.locator(".close-head .pill")).toHaveText("To decide");

  // Each account: the statement's closing balance and number of lines and
  // the amount to record, as events.jsonl has them, and In balance.
  for (const [accountName, statement, kind] of [
    ["Operating account", operating, "Fee"],
    ["Reserve account", reserve, "Interest"],
  ] as const) {
    const section = account(page, accountName);
    const summary = section.locator(".reconciliation-summary");
    await expect(summary.locator("h5")).toHaveText("After the prepared steps");
    await expect(summary.locator("dt")).toHaveText(SUMMARY_LABELS);
    await expect(summary.locator("dd").first()).toHaveText(statement.closing);
    await expect(summary.locator(".in-balance")).toHaveText("In balance");
    await expect(summary.getByRole("alert")).toHaveCount(0);
    const lines = section.locator(".close-lines > div");
    await expect(lines.first()).toHaveText(
      `Lines of the statement${statement.lines}`,
    );
    // Nothing is matched or recorded yet: one line is to record, every
    // other one matches by rule, and none matches no rule.
    await expect(lines).toHaveText([
      `Lines of the statement${statement.lines}`,
      "Matched0",
      `Match by rule${statement.lines - 1}`,
      "To record1",
      "Match no rule0",
    ]);
    const toRecord = section.getByRole("table", { name: "To record" });
    await expect(toRecord.locator("tbody tr")).toHaveCount(1);
    await expect(toRecord.locator("tbody td").nth(1)).toHaveText(kind);
    await expect(toRecord.locator("tbody td").nth(3)).toHaveText(
      statement.item,
    );
    await expect(
      section.getByRole("table", { name: "Lines that match no rule" }),
    ).toHaveCount(0);
  }

  // What the close checks: two conditions stop it, one for each account.
  const checks = page.getByRole("table", { name: "What the close checks" });
  await expect(checks.locator("tbody tr")).toHaveCount(5);
  await expect(
    checks.getByText("Stops the close", { exact: true }),
  ).toHaveCount(2);
  await expect(checks.getByText("Holds", { exact: true })).toHaveCount(3);

  // The seven steps, each proposed, with the fee's and the interest's
  // amounts.
  const steps = waiting.locator("table.close-steps tbody tr");
  await expect(steps).toHaveCount(7);
  for (const [index, words] of STEPS.entries()) {
    await expect(steps.nth(index).locator("td").nth(1)).toHaveText(words);
    await expect(steps.nth(index).locator(".pill")).toHaveText("To decide");
  }
  await expect(steps.nth(1).locator("td").nth(3)).toHaveText(operating.item);
  await expect(steps.nth(4).locator("td").nth(3)).toHaveText(reserve.item);
  await expect(waiting.getByRole("button")).toHaveText([
    "Approve and close",
    "Reject",
  ]);
  await photograph(page, WAITING, started);

  // One press: seven approvals, and nothing else.
  expect(made).toEqual(["POST /api/auth/login"]);
  await waiting.getByRole("button", { name: "Approve and close" }).click();
  await expect(waiting.locator(".close-head .pill")).toHaveText("Closed", {
    timeout: 60_000,
  });
  expect(made).toEqual([
    "POST /api/auth/login",
    ...Array(7).fill("POST /api/commands/approve_proposal"),
  ]);
  for (const index of STEPS.keys()) {
    await expect(steps.nth(index).locator(".pill")).toHaveText("Approved");
  }
  await expect(waiting.getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);
  // The desk's month is now February, which waits for its statements.
  await expect(
    page.getByRole("region", { name: "February 2025", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("A bank statement of this month is not in."),
  ).toBeVisible();
  // The header above the tabs has read again, and says what the close did.
  await expect(header).toContainText(`Closed through ${MONTH}`);
  await expect(header).toContainText("Open from February 2025");
  await expect(header).not.toContainText("No month closed");
  await photograph(page, CLOSED, started);

  // The Bank page: January, the latest closed month, is reconciled and in
  // balance for both accounts.
  await tabs.getByRole("link", { name: "Bank", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`${under}/bank$`));
  const bankAccount = page.getByLabel("Account");
  await expect(page.getByLabel("Month")).toHaveValue(PERIOD);
  for (const [accountName, statement] of [
    ["Operating account", operating],
    ["Reserve account", reserve],
  ] as const) {
    await bankAccount.selectOption({ label: accountName });
    await expect(bankAccount.locator("option:checked")).toHaveText(accountName);
    await expect(page.getByLabel("Month")).toHaveValue(PERIOD);
    await expect(page.getByText("Reconciled", { exact: true })).toBeVisible();
    await expect(page.getByText("In balance", { exact: true })).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
    // The first figure of the sum is the statement's closing balance.
    await expect(
      page
        .getByRole("table", { name: "Reconciliation", exact: true })
        .locator("td.number")
        .first(),
    ).toHaveText(statement.closing);
    const lines = page
      .getByRole("table", { name: "Statement" })
      .locator("tbody tr");
    await expect(lines).toHaveCount(statement.lines);
    // No line is left unmatched: the count above the table says so.
    await expect(
      page
        .locator(".line-counts > div")
        .filter({ hasText: "Not matched" })
        .locator("dd"),
    ).toHaveText("0");
  }

  // The trial balance of January is closed.
  await tabs.getByRole("link", { name: "Trial balance", exact: true }).click();
  await expect(page.getByLabel("Month")).toHaveValue(PERIOD);
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  await expect(page.getByText("In balance", { exact: true })).toBeVisible();

  // The list of the associations says so too: by the header's link, which
  // keeps the tab, the association's row is closed through January.
  await header.getByRole("link", { name: "Change association" }).click();
  await expect(page).toHaveURL(/\/associations\?tab=trial-balance$/);
  await expect(row.locator("td").nth(5)).toHaveText(MONTH);

  // Nothing but the sign-in and the seven approvals was sent.
  expect(made).toEqual([
    "POST /api/auth/login",
    ...Array(7).fill("POST /api/commands/approve_proposal"),
  ]);
});
